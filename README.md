# Vue Film App

A movie discovery application with a conversational assistant: describe what you feel like watching, refine the request in the chat, and get films that really exist.

The frontend is built with Vue 3 and TypeScript, the backend with Django. Google Gemini interprets the requests and suggests films, and every suggestion is checked against the OMDb database before it is shown. It is also a hands-on project for exploring Python, Django, and how to make AI-generated results reliable.

## Features

### Film assistant
- **Natural-language search:** Ask for films in your own words, in your own language.
- **Conversation memory:** The assistant receives the last five exchanges, so a short reply such as "something more recent" is understood in context.
- **Verified suggestions:** Gemini calls a tool that looks up each title on OMDb, and replaces the films that are not found.
- **Follow-up questions:** Each answer can include a question that helps refine the search.
- **Search quality tracking:** The backend stores each chat search, with the number of suggested titles and of those not found.

### Film browsing
- **Title search:** Search the OMDb catalogue, with debounced requests while typing.
- **Film details:** View release year, genre, director, actors, and plot in a modal.
- **Wishlist:** Add or remove films. The list is kept in the browser.
- **Persistent results:** The latest results and the conversation survive a page refresh, and end when the tab is closed.

## Tech stack

- **Frontend:** Vue 3, TypeScript, Vite, Pinia, Axios, Bulma, Font Awesome, Lodash
- **Backend:** Python 3.13, Django 6, Google Gen AI SDK (Gemini), Requests, SQLite
- **Development:** Docker, Docker Compose

## How the assistant works

1. The chat sends the message to Django, with the ID of the current session.
2. The backend loads the last five exchanges of that session and passes them to Gemini with the new message.
3. Gemini picks candidate films and checks each one with the `verify_film` tool, which queries OMDb.
4. The backend checks on OMDb any returned title that the tool has not already confirmed, and leaves out those it cannot find.
5. The search is saved, and the films are returned with their OMDb details and the follow-up question.

The AI provider and the film database sit behind abstract classes, so either can be replaced without changing the rest of the application.

### Design decisions

The main choices, with the alternatives considered and their trade-offs:

- [Verify every suggested film on OMDb](docs/decisions/001-verified-suggestions.md)
- [Give the assistant a memory of the conversation](docs/decisions/002-conversation-memory.md)

## Project structure

```text
vue-film-app/
├── backend/
│   ├── config/              # Django project configuration
│   ├── films/               # Search endpoint, models, and tests
│   │   └── services/
│   │       ├── ai/          # AI providers (Gemini)
│   │       ├── api_films/   # Film databases (OMDb)
│   │       └── film_search.py
│   └── public/              # Public views and templates
├── frontend/
│   └── src/
│       ├── components/      # Search, film cards, details modal, chat
│       ├── App.vue
│       ├── interfaces.ts
│       └── store.ts         # Pinia application state
├── docs/decisions/          # Design decisions
└── compose.yaml
```

## Getting started

You need Docker with Docker Compose, an OMDb API key, and a Google Gemini API key.

### 1. Configure the environment variables

Create `backend/.env`:

```env
SECRET_KEY=a_long_random_string
GEMINI_API_KEY=your_gemini_api_key
OMDB_API_KEY=your_omdb_api_key
```

Create `frontend/.env`:

```env
VITE_OMDB_API_KEY=your_omdb_api_key
```

Both files are excluded from version control.

### 2. Start the application

From the project root:

```bash
docker compose up --build
```

On the first run, create the database tables from another terminal:

```bash
docker compose exec backend python manage.py migrate
```

### 3. Open the application

- **Frontend:** http://localhost:5173
- **Backend API:** http://localhost:8000/api/films/search/

The source directories are mounted into the containers, so code changes are picked up during development.

## Search API

```http
GET /api/films/search/?s=<message>
GET /api/films/search/<session-uuid>/?s=<message>
```

With a session UUID, the search is saved and the previous exchanges of that session are used as context. Without it, each request is independent and nothing is saved.

```bash
curl --get "http://localhost:8000/api/films/search/" \
  --data-urlencode "s=Find a comedy from the 1980s"
```

The JSON response contains:

- `films`: the verified films, with their OMDb details
- `titles`: the titles suggested by Gemini
- `genre`, `year`, `director`, `actors`, `language`: the filters stated by the user
- `reason`: how the request was interpreted
- `suggest`: the follow-up question for the user

The endpoint accepts only GET requests, and returns HTTP 400 when the message is missing or shorter than three characters.

## Development

Run the backend tests:

```bash
docker compose exec backend python manage.py test
```

Gemini and OMDb are replaced with test doubles, so the tests need no API keys or network connection.

To run the frontend outside Docker, from the `frontend/` directory:

```bash
npm install
npm run dev
npm run build    # Production build
npm run preview  # Preview the production build
```

## Known limitations

- The title search calls OMDb directly from the browser, so the key in `frontend/.env` is visible to users. The Gemini key stays on the server.
- When Gemini is temporarily unavailable, the request is not retried: the chat asks the user to try again.
- The wishlist is stored in the browser and is not shared across devices.
