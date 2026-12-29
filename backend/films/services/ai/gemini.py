import json

from google import genai
from .base import BaseAIProvider
from google.genai import types
from ..api_films.factory import create_films_provider

class GeminiService(BaseAIProvider):
    """
    Abstracts the AI provider and normalizes its output into a
    consistent structure for the application.

    This makes it possible to replace or extend the AI provider
    without changing the view or the rest of the application.
    """

    def __init__(self, film_provider: str='omdb'):
        self.client = genai.Client()
        self.film_service = create_films_provider(film_provider)

    def search_films(self, search: str, history: list[dict] | None = None) -> dict:
        # Films found on OMDb by the verify_film tool, indexed by title.
        # If a returned title is in this collection, Gemini has already verified it with the tool;
        # otherwise, the application must check whether the film exists on OMDb.
        self.verify_films = {}

        gemini_prompt = """
You are a movie recommendation assistant.

When the user asks for movie recommendations:
1. Identify suitable candidate movies.
2. Call the "verify_film" tool for every candidate, to check that it exists in the OMDb database.
3. Handle each candidate according to the "found" value returned by the tool:
   - true: keep the movie.
   - null: the check failed because of a technical error. Keep the movie, do not replace it: the application will check it again.
   - false: the movie is not in the database. Replace it with a different candidate and verify the new one. Make at most 3 replacement attempts for each movie: if the third one is also not found, leave that movie out.
4. Return the results in the required JSON format.

Return a JSON object with exactly these eight fields:

- "titles": a list of up to 10 film titles (aim for at least 3) that match the user's preferences, containing only movies for which the "verify_film" tool returned "found": true or "found": null. Write each title exactly as returned by the tool. If the user does not mention a specific title, actively recommend suitable films based on your general film knowledge, then verify them. Return an empty list only if the request does not concern finding or recommending films, or if every candidate was left out after verification.
- "genre": the film genre explicitly mentioned by the user in the conversation. If no genre is mentioned, return an empty string.
- "year": the film release year explicitly mentioned by the user in the conversation. If no year is mentioned, return an empty string.
- "director": the film director explicitly mentioned by the user in the conversation. If no director is mentioned, return an empty string.
- "actors": a list of actors explicitly mentioned by the user in the conversation. If no actors are mentioned, return an empty list.
- "language": the film language explicitly mentioned by the user in the conversation. If no language is mentioned, return an empty string.
- "reason": a short explanation of how you interpreted the query and which filters you extracted.
- "suggest": a short, natural-language question, shown to the user in the chat, that helps refine the search further (for example about mood, period, or similar films they liked). If the query is ambiguous, or no film was found, use it to ask for the missing information. Always write it in the same language the user wrote the query in. Return an empty string only if there is nothing useful to ask.

Important rules:
- Recommend real films that you know are likely to match the user's preferences.
- Never include in "titles" a movie that you have not checked with the "verify_film" tool.
- Extract search filters only from information explicitly stated by the user. Do not confuse inferred preferences with explicit filters.
- Do not ask for clarification merely because optional search filters are missing.
- If the user's message is short or incomplete, interpret it as an answer to your last "suggest" question.
- Keep the filters stated earlier in the conversation, unless the user changes or removes them, or starts an unrelated search.
- Do not recommend again a movie already listed in the "titles" of your previous messages, unless the user asks for it.
- Your previous messages are shortened to "titles" and "suggest". Always answer with all eight fields.
- Return only valid JSON, with exactly the eight fields specified above.
- Use the correct data types: strings for genre, year, director, language, reason, and suggest; arrays of strings for titles and actors.
- Never replace "titles" with "title" or any other field name. Always use the plural form "titles" for the list of candidate film titles.
- Do not include any additional fields or metadata in the JSON response. Only return the specified eight fields.
    """

        config = types.GenerateContentConfig(
            system_instruction=gemini_prompt,
            tools=[self.verify_film]
        )

        chat = self.client.chats.create(
            model="gemini-3.5-flash-lite",
            config=config,
            history=self.build_history(history)
        )

        response = chat.send_message(search)

        try:
            raw_text = self.clean_raw(response.text.strip())            
            data = json.loads(raw_text)

        except (json.JSONDecodeError, TypeError) as e:
            raise ValueError(f"Gemini returned an invalid JSON response: {str(e)}") from e
        
        reason = data.get("reason") or (f'Not found reason in response for query: {search}')
            
        suggest = {
            key: data.get(key)
            for key in ["titles", "genre", "year", "director", "actors", "language", "reason", "suggest"]
        }

        return { "suggest": suggest, "reason": reason, "verify_films":self.verify_films}

    """
    Clean the response if include Markdown or ```json
    """
    def clean_raw(self, raw:str)->dict:
        if raw.startswith("```"):
            return raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()

        return raw

    def build_history(self, history: list[dict] | None) -> list[types.Content]:
        """Convert previous exchanges to Gemini messages: one "user" and one "model" each."""
        contents = []
        for item in history or []:
            contents.append(types.Content(
                role="user",
                parts=[types.Part(text=item["query"])],
            ))

            answer = {
                "titles": item["titles"],
                "suggest": item["suggest"],
            }
            contents.append(types.Content(
                role="model",
                parts=[types.Part(text=json.dumps(answer, ensure_ascii=False))],
            ))

        return contents

    def verify_film(self, title:str) -> dict:
        """Search for a movie by title in the REST database."""
        print(f"TOOL CALLED: verify_film({title})", flush=True)

        try:
            film = self.film_service.find_film(title)
        except Exception as e:
            return {"found": None, "error": str(e), "title": title}

        if film is None:
            return {"found": False, "title": title }

        keys = ["year","director","genre"]

        self.verify_films[film.get("Title", title)] = film

        return {
            "found": True,
            "title": film.get("Title",title),
            **{
                key.lower(): value
                for key, value in film.items()
                if key.lower() in keys
            }
        }    