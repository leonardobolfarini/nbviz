import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from flask import Flask
from src.routes.files import files_bp
from src.utils.clean_up import remove_analysis_file


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.file = self.folder / 'results.csv'
        self.content = ('Title,Year\n' + 'A study,2020\n' * 1000).encode()
        self.file.write_bytes(self.content)
        app = Flask(__name__)
        app.register_blueprint(files_bp)
        self.client = app.test_client()
        self.folder_patch = patch('src.routes.files.OUTPUT_FOLDER', str(self.folder))
        self.folder_patch.start()
        self.addCleanup(self.folder_patch.stop)

    def test_original_and_zip_downloads_and_cached_archive(self):
        original = self.client.get('/download/results.csv')
        self.assertEqual(original.data, self.content)
        response = self.client.get('/download/results.csv?format=zip')
        self.assertEqual(response.status_code, 200)
        self.assertIn('results.csv.zip', response.headers['Content-Disposition'])
        with ZipFile(BytesIO(response.data)) as archive:
            self.assertEqual(archive.namelist(), ['results.csv'])
            self.assertEqual(archive.read('results.csv'), self.content)
        self.assertLess(len(response.data), len(self.content))
        archive_file = self.folder / 'results.csv.zip'
        before = archive_file.stat().st_mtime_ns
        response.close()
        again = self.client.get('/download/results.csv?format=zip')
        self.assertEqual(archive_file.stat().st_mtime_ns, before)
        again.close()
        original.close()

    def test_range_request_and_expiry_cleanup(self):
        complete = self.client.get('/download/results.csv?format=zip')
        content = complete.data
        partial = self.client.get('/download/results.csv?format=zip', headers={'Range': 'bytes=10-29'})
        self.assertEqual(partial.status_code, 206)
        self.assertEqual(partial.data, content[10:30])
        self.assertTrue(partial.headers['Content-Range'].startswith('bytes 10-29/'))
        complete.close()
        partial.close()
        remove_analysis_file(str(self.folder), '/download/results.csv')
        self.assertFalse(self.file.exists())
        self.assertFalse((self.folder / 'results.csv.zip').exists())

    def test_missing_file(self):
        self.assertEqual(self.client.get('/download/missing.csv?format=zip').status_code, 404)


if __name__ == '__main__':
    unittest.main()
