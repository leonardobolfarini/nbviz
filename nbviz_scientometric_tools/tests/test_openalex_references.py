import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import requests

from nbviz_scientometric_tools import openalex


class OpenAlexHandler(BaseHTTPRequestHandler):
    requests_seen = []
    fail_references = False

    def log_message(self, *_args):
        pass

    def do_GET(self):
        params = parse_qs(urlparse(self.path).query)
        self.requests_seen.append(params)
        if 'search' in params:
            response = {'results': [{
                'title': 'Original', 'publication_year': 2020,
                'referenced_works': [f'https://openalex.org/W{i}' for i in range(1, 102)] + ['https://openalex.org/W1', 'https://openalex.org/W999'],
            }], 'meta': {'next_cursor': None}}
        elif self.fail_references:
            self.send_response(503)
            self.end_headers()
            return
        else:
            refs = params['filter'][0].removeprefix('ids.openalex:').split('|')
            results = []
            for ref in refs:
                if ref == 'https://openalex.org/W999':
                    continue
                results.append({
                    'id': ref, 'title': 'Paper', 'publication_year': 2019,
                    'authorships': [{'author': {'display_name': 'Jane Smith'}}],
                    'primary_location': {'source': {'display_name': 'Journal'}},
                    'biblio': {'volume': '2', 'first_page': '5', 'last_page': '8'},
                    'doi': 'https://doi.org/10/x',
                })
            response = {'results': results, 'meta': {}}
        payload = json.dumps(response).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


class ReferencesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), OpenAlexHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f'http://127.0.0.1:{cls.server.server_port}/works'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()

    def setUp(self):
        OpenAlexHandler.requests_seen = []
        OpenAlexHandler.fail_references = False

    def test_option_off_avoids_reference_requests(self):
        with patch.object(openalex, 'OPENALEX_WORKS_URL', self.url):
            data = openalex.fetch_openalex_works('query', 'key', limit=1)
        self.assertEqual(len(OpenAlexHandler.requests_seen), 1)
        self.assertIn('https://openalex.org/W1', data['References'][0])

    def test_option_on_batches_unique_ids_and_preserves_missing(self):
        with patch.object(openalex, 'OPENALEX_WORKS_URL', self.url):
            data = openalex.fetch_openalex_works('query', 'key', limit=1, full_references=True)
        requests_seen = OpenAlexHandler.requests_seen
        self.assertEqual(len(requests_seen), 3)
        self.assertEqual(len(requests_seen[1]['filter'][0].split('|')), 100)
        self.assertNotIn('search', requests_seen[1])
        self.assertNotIn('cursor', requests_seen[1])
        self.assertEqual(requests_seen[1]['api_key'], ['key'])
        citations = data['References'][0].split('; ')
        self.assertIn('smith j., 2019, Paper, Journal, v. 2, p. 5-8, https://doi.org/10/x', citations[0])
        self.assertEqual(citations[0], citations[-2])
        self.assertEqual(citations[-1], 'https://openalex.org/W999')

    def test_reference_failure_fails_processing(self):
        OpenAlexHandler.fail_references = True
        with patch.object(openalex, 'OPENALEX_WORKS_URL', self.url), self.assertRaises(requests.HTTPError):
            openalex.fetch_openalex_works('query', 'key', full_references=True)

    def test_merged_id(self):
        class Session:
            def get(self, *_args, **_kwargs):
                class Response:
                    def raise_for_status(self): pass
                    def json(self):
                        return {'meta': {'merged_ids': [{'id': 'old', 'merge_into_id': 'new'}]}, 'results': [{'id': 'new', 'title': 'Title'}]}
                return Response()
        rows = [{'References': 'old; missing'}]
        openalex.resolve_references(Session(), 'unused', rows)
        self.assertEqual(rows[0]['References'], 'Title; missing')


if __name__ == '__main__':
    unittest.main()
