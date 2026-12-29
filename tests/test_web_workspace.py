"""使用临时素材库和模拟平台验证工作台接口，不接触本机账号。"""
import io
import sqlite3
import tempfile
import unittest
from contextlib import closing
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import AsyncMock, patch


@unittest.skipUnless(all(find_spec(name) for name in ('playwright', 'xhs', 'flask', 'flask_cors')), 'Web dependencies missing')
class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        import sau_backend
        self.backend = sau_backend
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for folder in ('db', 'videoFile'):
            (self.root / folder).mkdir()
        self.db = self.root / 'db' / 'database.db'
        with closing(sqlite3.connect(self.db)) as conn:
            conn.executescript('''
                CREATE TABLE user_info (id INTEGER PRIMARY KEY, type INTEGER, filePath TEXT, userName TEXT, status INTEGER);
                INSERT INTO user_info VALUES (1, 2, 'account-a.json', 'A', 0), (2, 3, 'account-b.json', 'B', 1);
                CREATE TABLE file_records (id INTEGER PRIMARY KEY, filename TEXT, filesize REAL,
                    upload_time DATETIME DEFAULT CURRENT_TIMESTAMP, file_path TEXT);
            ''')
        base = patch.object(sau_backend, 'BASE_DIR', self.root)
        base.start()
        self.addCleanup(base.stop)
        self.client = sau_backend.app.test_client()

    def test_unicode_upload_list_preview(self):
        result = self.client.post('/uploadSave', data={'file': (io.BytesIO(b'video'), '作品.mp4'), 'filename': '夏日'})
        self.assertEqual(result.status_code, 200)
        file = result.json['data']
        self.assertEqual(file['filename'], '夏日.mp4')
        self.assertTrue(file['filepath'].endswith('.mp4'))
        self.assertEqual(self.client.get('/getFiles').json['data'][0]['file_path'], file['filepath'])
        with self.client.get('/getFile', query_string={'filename': file['filepath']}) as preview:
            self.assertEqual(preview.data, b'video')
        invalid = self.client.post('/uploadSave', data={'file': (io.BytesIO(b'video'), 'a.mp4'), 'filename': '../x'})
        self.assertEqual(invalid.status_code, 400)

    def test_account_status_both_directions(self):
        with patch.object(self.backend, 'check_cookie', AsyncMock(side_effect=[True, False])) as check:
            self.assertEqual([row[4] for row in self.client.get('/getAccounts').json['data']], [0, 1])
            check.assert_not_awaited()
            self.assertEqual([row[4] for row in self.client.get('/getValidAccounts').json['data']], [1, 0])
            self.assertEqual([row[4] for row in self.client.get('/getAccounts').json['data']], [1, 0])

    def test_drafts_never_fall_back_to_public_submission(self):
        draft = {'title': '标题', 'fileList': ['video.mp4'], 'accountList': ['account.json'], 'type': 3, 'isDraft': True}
        with patch.object(self.backend, 'post_video_DouYin') as submit:
            self.assertEqual(self.client.post('/postVideo', json=draft).status_code, 400)
            self.assertEqual(self.client.post('/postVideoBatch', json=[]).status_code, 400)
            self.assertEqual(self.client.post('/postVideoBatch', json=[dict(draft, isDraft=False), draft]).status_code, 400)
            submit.assert_not_called()

    def test_docs_and_ui_share_business_routes(self):
        spec = self.client.get('/openapi.json').json
        rules = {r.rule: r.methods for r in self.backend.app.url_map.iter_rules()}
        for path, methods in spec['paths'].items():
            for method in methods:
                self.assertIn(method.upper(), rules[path])
        self.assertIn('OpenAPI', self.client.get('/llms.txt').get_data(as_text=True))
