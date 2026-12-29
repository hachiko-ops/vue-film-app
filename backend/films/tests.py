import json
from unittest.mock import patch
from uuid import uuid4

from django.test import TestCase

from .models import SearchRequest
from .services.ai.gemini import GeminiService
from .services.film_search import HISTORY_LIMIT, FilmSearchService

# Gemini and OMDb are always replaced: no test uses the network or the API keys
GEMINI_CLIENT = 'films.services.ai.gemini.genai.Client'
FIND_FILM = 'films.services.api_films.omdb.OMDBService.find_film'
CREATE_AI_PROVIDER = 'films.services.film_search.create_ai_provider'


class SearchViewTests(TestCase):
    """
    Rule: the search endpoint rejects invalid messages, and returns only films found on OMDb.
    Code under test: films/views.py, with the services it calls.
    """

    def test_search_view_no_param(self):
        """
        Scenario: the request has no "s" parameter.
        Expected: HTTP 400 with an explanation.
        If it fails: empty searches reach Gemini, or the URL has changed (a 301 means a missing final slash).
        """
        response = self.client.get('/api/films/search/')

        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(response.json()['error'], 'Search parameter is required')

    def test_search_view_short_param(self):
        """
        Scenario: the message has only two characters.
        Expected: HTTP 400 with an explanation.
        If it fails: the minimum length is no longer checked before calling Gemini.
        """
        response = self.client.get('/api/films/search/', {'s': 'ab'})

        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(response.json()['error'], 'Search parameter must be at least 3 characters long')

    @patch(FIND_FILM)
    @patch(GEMINI_CLIENT)
    def test_search_view(self, gemini_client, find_film):
        """
        Scenario: Gemini suggests two titles without using its tool, and only one exists on OMDb.
        Expected: HTTP 200 with the existing film and the follow-up question.
        If it fails: films that do not exist reach the user, or the response format has changed.
        """
        chat = gemini_client.return_value.chats.create.return_value
        chat.send_message.return_value.text = json.dumps({
            'titles': ['Airplane!', 'Invented Film'],
            'suggest': 'Something more recent?',
        })
        find_film.side_effect = lambda title: {'Title': title} if title == 'Airplane!' else None

        response = self.client.get('/api/films/search/', {'s': 'Una commedia degli anni 80'})

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['films'], [{'Title': 'Airplane!'}], response.content)
        self.assertEqual(response.json()['suggest'], 'Something more recent?', response.content)


class ConversationHistoryTests(TestCase):
    """
    Rule: the AI provider receives the latest exchanges of the current session only.
    Code under test: FilmSearchService in films/services/film_search.py.
    """

    def setUp(self):
        patcher = patch(CREATE_AI_PROVIDER)
        self.ai_provider = patcher.start().return_value
        self.addCleanup(patcher.stop)

        self.ai_provider.search_films.return_value = {
            'suggest': {'titles': []},
            'reason': 'Test',
            'verify_films': {},
        }
        self.session_id = str(uuid4())

    def save_exchange(self, query, session_id=None):
        SearchRequest.objects.create(
            session_id=session_id or self.session_id,
            search_query=query,
            filters={'titles': [f'Film for {query}'], 'suggest': f'Question for {query}', 'films': [{}]},
            reason='Test',
        )

    def received_history(self, session_id):
        """Run a search and return the history received by the AI provider."""
        FilmSearchService().search_films('new message', session_id)

        return self.ai_provider.search_films.call_args.args[1]

    def test_order_and_limit(self):
        """
        Scenario: the session has two exchanges more than the limit.
        Expected: only the latest ones, from the oldest to the most recent, without the new message.
        If it fails: Gemini reads the conversation backwards, or forgets the latest messages.
        """
        total = HISTORY_LIMIT + 2
        for number in range(total):
            self.save_exchange(f'message {number}')

        history = self.received_history(self.session_id)

        expected = [f'message {number}' for number in range(2, total)]
        self.assertEqual([item['query'] for item in history], expected, history)

    def test_exchange_content(self):
        """
        Scenario: the session has one saved exchange.
        Expected: only the query, the titles and the question, as described in BaseAIProvider.
        If it fails: a key no longer matches the one providers read, or full film details are sent to Gemini.
        """
        self.save_exchange('comedy')

        history = self.received_history(self.session_id)

        self.assertEqual(history, [{
            'query': 'comedy',
            'titles': ['Film for comedy'],
            'suggest': 'Question for comedy',
        }])

    def test_other_session(self):
        """
        Scenario: the only saved exchange belongs to another session.
        Expected: empty history.
        If it fails: a user's conversation is mixed with someone else's.
        """
        self.save_exchange('private message', session_id=str(uuid4()))

        history = self.received_history(self.session_id)

        self.assertEqual(history, [], history)

    def test_no_session(self):
        """
        Scenario: the search has no session ID.
        Expected: empty history, and the search is not saved.
        If it fails: independent searches influence each other, or are saved without a session.
        """
        self.save_exchange('comedy')

        history = self.received_history(None)

        self.assertEqual(history, [], history)
        self.assertEqual(SearchRequest.objects.count(), 1)


class GeminiRequestTests(TestCase):
    """
    Rule: Gemini receives the rules, the history and the new message as separate parts.
    Code under test: GeminiService in films/services/ai/gemini.py.
    """

    def setUp(self):
        patcher = patch(GEMINI_CLIENT)
        self.chats = patcher.start().return_value.chats
        self.addCleanup(patcher.stop)

        self.chat = self.chats.create.return_value
        self.chat.send_message.return_value.text = '{"titles": []}'

    def test_history_format(self):
        """
        Scenario: one previous exchange, with accented letters.
        Expected: a "user" message with the query, then a "model" message with titles and question as JSON.
        If it fails: Gemini rejects the request, or does not know who said what.
        """
        contents = GeminiService().build_history([
            {'query': 'commedia', 'titles': ['Totò'], 'suggest': 'Più recente?'},
        ])

        self.assertEqual([content.role for content in contents], ['user', 'model'], contents)
        self.assertEqual(contents[0].parts[0].text, 'commedia')
        self.assertEqual(contents[1].parts[0].text, '{"titles": ["Totò"], "suggest": "Più recente?"}')

    def test_no_history(self):
        """
        Scenario: first message of a conversation.
        Expected: no previous messages, and no error.
        If it fails: every new conversation breaks at the first message.
        """
        self.assertEqual(GeminiService().build_history(None), [])

    def test_message_and_rules(self):
        """
        Scenario: a new message with one previous exchange.
        Expected: the message is sent alone, the rules are in the system instruction, the history is attached.
        If it fails: the rules are mixed with the user's text, or the assistant has lost its memory.
        """
        GeminiService().search_films('più recente', [
            {'query': 'commedia', 'titles': ['Totò'], 'suggest': 'Più recente?'},
        ])

        options = self.chats.create.call_args.kwargs
        rules = options['config'].system_instruction

        self.chat.send_message.assert_called_once_with('più recente')
        self.assertIn('verify_film', rules)
        self.assertNotIn('più recente', rules)
        self.assertEqual(len(options['history']), 2, options['history'])
