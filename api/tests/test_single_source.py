import importlib
import sys
import tempfile
import types
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import polars as pl
from flask import Flask
from flask_jwt_extended import JWTManager, create_access_token
from src.routes.files import files_bp


class SingleSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fake_main = types.ModuleType('main')
        fake_main.app = Flask(__name__)
        with patch.dict(sys.modules, {'main': fake_main}):
            cls.processing = importlib.import_module('src.tasks.processing')

    def setUp(self):
        app = Flask(__name__)
        app.config['JWT_SECRET_KEY'] = 'test-secret-which-is-at-least-32-bytes-long'
        JWTManager(app)
        app.register_blueprint(files_bp)
        self.client = app.test_client()
        with app.app_context():
            self.headers = {'Authorization': 'Bearer ' + create_access_token(identity='test@example.com')}

    def test_submissions_accept_one_source_and_reject_none(self):
        for source in ('scopus', 'wos', 'openalex', 'none'):
            with self.subTest(source=source), tempfile.TemporaryDirectory() as folder, patch('src.routes.files.INPUT_FOLDER', folder), patch('src.routes.files.db') as db, patch('src.routes.files.processing_queue') as queue, patch('src.routes.files.Analyses') as analysis_cls:
                db.session.scalars.return_value.one.return_value = SimpleNamespace(id=uuid4(), openalex_api_key_encrypted='key')
                analysis_cls.return_value = SimpleNamespace(id=uuid4(), status='pending')
                queue.enqueue.return_value.id = 'job-id'
                data = {'title': 'Teste', 'outputFormat': 'scopus'}
                if source == 'scopus':
                    data['scopusFile'] = (BytesIO(b'Title\nTeste\n'), 'test.csv')
                elif source == 'wos':
                    data['wosFile'] = (BytesIO(b'TI\nTeste\n'), 'test.txt')
                elif source == 'openalex':
                    data['searchTerm'] = 'teste'
                response = self.client.post('/process', headers=self.headers, data=data)
                self.assertEqual(response.status_code, 400 if source == 'none' else 202)

    def test_missing_output_format_is_a_client_error(self):
        with patch('src.routes.files.db') as db:
            response = self.client.post('/process', headers=self.headers, data={
                'title': 'Teste', 'searchTerm': 'teste',
            })
            self.assertEqual(response.status_code, 400)
            self.assertIn('formato de saída', response.json['message'])
            db.session.scalars.assert_not_called()

    def test_reference_option_reaches_worker_queue(self):
        with tempfile.TemporaryDirectory() as folder, patch('src.routes.files.INPUT_FOLDER', folder), patch('src.routes.files.db') as db, patch('src.routes.files.processing_queue') as queue, patch('src.routes.files.Analyses') as analysis_cls:
            db.session.scalars.return_value.one.return_value = SimpleNamespace(id=uuid4(), openalex_api_key_encrypted='key')
            analysis_cls.return_value = SimpleNamespace(id=uuid4(), status='pending')
            queue.enqueue.return_value.id = 'job-id'
            response = self.client.post('/process', headers=self.headers, data={
                'title': 'Teste', 'outputFormat': 'scopus', 'searchTerm': 'teste', 'fullReferences': 'true',
            })
            self.assertEqual(response.status_code, 202)
            self.assertTrue(queue.enqueue.call_args.args[-1])
            self.assertEqual(queue.enqueue.call_args.kwargs['job_timeout'], 86400)

    def test_worker_passes_reference_option_to_openalex(self):
        processing = self.processing
        with tempfile.TemporaryDirectory() as folder, patch.object(processing, 'OUTPUT_FOLDER', folder), patch.object(processing, 'db') as db, patch.object(processing, 'decrypt_openalex_key', return_value='key'), patch.object(processing.st, 'fetch_openalex_works', return_value=pl.DataFrame()) as fetch:
            input_folder = Path(folder) / 'input'
            input_folder.mkdir()
            analysis = SimpleNamespace(id=uuid4(), status='pending', title='Teste', user=SimpleNamespace(openalex_api_key_encrypted='encrypted'))
            db.session.get.return_value = analysis
            processing.process_analysis(str(analysis.id), None, None, 'search', 'openalex', None, str(input_folder), True)
            fetch.assert_called_once_with('search', 'key', limit=None, full_references=True)
            self.assertEqual(analysis.status, 'finished')

    def test_worker_processes_one_source_and_deduplicates(self):
        processing = self.processing
        cases = [
            ('scopus', b'Authors,Title,Year,DOI,Document Type\nA,Study,2020,10/x,article\nB,Other,2021,10/x,review\n'),
            ('wos', b'AU\tTI\tPY\tDI\tDT\nA\tStudy\t2020\t10/x\tarticle\nB\tOther\t2021\t10/x\treview\n'),
            ('openalex', None),
        ]
        for source, content in cases:
            with self.subTest(source=source), tempfile.TemporaryDirectory() as folder, patch.object(processing, 'OUTPUT_FOLDER', folder), patch.object(processing, 'db') as db, patch.object(processing, 'decrypt_openalex_key', return_value='key'), patch.object(processing.st, 'fetch_openalex_works') as fetch:
                input_folder = Path(folder) / 'input'
                input_folder.mkdir()
                path = input_folder / 'data'
                if content:
                    path.write_bytes(content)
                analysis = SimpleNamespace(id=uuid4(), status='pending', title='Teste', user=SimpleNamespace(openalex_api_key_encrypted='encrypted'))
                db.session.get.return_value = analysis
                fetch.return_value = pl.DataFrame([
                    {'Author':'a', 'Title':'study', 'Year':'2020', 'Source':'journal', 'DOI':'10/x', 'Abstract':'text', 'Keyword':'key', 'References':'ref', 'Type':'article', '_database':'openalex'},
                    {'Author':'b', 'Title':'other', 'Year':'2021', 'Source':'journal', 'DOI':'10/x', 'Abstract':'text', 'Keyword':'key', 'References':'ref', 'Type':'review', '_database':'openalex'},
                ])
                processing.process_analysis(str(analysis.id), str(path) if source == 'scopus' else None, str(path) if source == 'wos' else None, 'search' if source == 'openalex' else None, 'scopus', None, str(input_folder))
                self.assertEqual(analysis.status, 'finished')
                self.assertEqual(pl.read_csv(Path(folder) / Path(analysis.download_url).name).height, 1)
                self.assertEqual(pl.read_csv(Path(folder) / Path(analysis.removed_url).name).height, 1)

    def test_empty_openalex_results_produce_empty_files(self):
        processing = self.processing
        with tempfile.TemporaryDirectory() as folder, patch.object(processing, 'OUTPUT_FOLDER', folder), patch.object(processing, 'db') as db, patch.object(processing, 'decrypt_openalex_key', return_value='key'), patch.object(processing.st, 'fetch_openalex_works', return_value=pl.DataFrame()):
            input_folder = Path(folder) / 'input'
            input_folder.mkdir()
            analysis = SimpleNamespace(id=uuid4(), status='pending', title='Teste', user=SimpleNamespace(openalex_api_key_encrypted='encrypted'))
            db.session.get.return_value = analysis
            processing.process_analysis(str(analysis.id), None, None, 'search', 'openalex', None, str(input_folder))
            self.assertEqual(analysis.status, 'finished')
            self.assertEqual(pl.read_csv(Path(folder) / Path(analysis.download_url).name).height, 0)


if __name__ == '__main__':
    unittest.main()
