"""只在内存中注册文档蓝图，不启动浏览器、不读写账号或素材。"""
import ast
import unittest
from importlib.util import find_spec
from pathlib import Path


@unittest.skipUnless(find_spec('flask'), 'Flask is not installed')
class ApiDocsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from flask import Flask
        from api_docs import api_docs

        app = Flask(__name__, static_folder=None)
        app.testing = True
        app.register_blueprint(api_docs)
        cls.client = app.test_client()
        cls.spec = cls.client.get('/openapi.json').get_json()
        cls.guide = cls.client.get('/llms.txt').get_data(as_text=True)

    def test_read_only_documents(self):
        for path, mime in [('/openapi.json', 'application/json'), ('/llms.txt', 'text/plain')]:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.mimetype, mime)
                self.assertEqual(self.client.post(path).status_code, 405)
                self.assertNotIn('data:image/', response.get_data(as_text=True))
        self.assertEqual(self.spec['openapi'], '3.1.0')
        self.assertIn('./openapi.json', self.guide)

    def test_business_routes_match_backend_and_agent_guide(self):
        # 从装饰器提取契约，避免导入真实后端及其上传器依赖。
        source = Path(__file__).resolve().parents[1] / 'sau_backend.py'
        routes = set()
        for func in ast.parse(source.read_text(encoding='utf-8-sig')).body:
            for decorator in getattr(func, 'decorator_list', []):
                if not isinstance(decorator, ast.Call) or ast.unparse(decorator.func) != 'app.route':
                    continue
                path = ast.literal_eval(decorator.args[0])
                if path in {'/', '/assets/<filename>', '/favicon.ico', '/vite.svg'}:
                    continue
                methods = next((ast.literal_eval(k.value) for k in decorator.keywords if k.arg == 'methods'), ['GET'])
                routes.update((path, method.lower()) for method in methods)
        paths = self.spec['paths']
        self.assertEqual({(path, method) for path in paths for method in paths[path]}, routes)
        operation_ids = set()
        for path, method in routes:
            with self.subTest(path=path):
                op = paths[path][method]
                self.assertIn(f'`{method.upper()} {path}`', self.guide)
                self.assertNotIn(op['operationId'], operation_ids)
                operation_ids.add(op['operationId'])
                self.assertTrue(op['responses']['200']['content'])
                self.assertTrue(set(op['responses']) - {'200'})
                if method == 'post':
                    self.assertTrue(op['x-requires-confirmation'])
                    content = op['requestBody']['content']
                    value = next(iter(content.values()))
                    schema, example = value['schema'], value['example']
                    if schema['type'] == 'array':
                        schema, example = schema['items'], example[0]
                    self.assertLessEqual(set(schema['required']), set(example))
                    self.assertLessEqual(set(example), set(schema['properties']))

    def test_side_effects_and_login_boundary(self):
        paths = self.spec['paths']
        for path in ('/deleteFile', '/deleteAccount', '/getValidAccounts', '/login'):
            self.assertTrue(paths[path]['get']['x-requires-confirmation'])
            self.assertIn('危险 GET', paths[path]['get']['description'])
        self.assertFalse(paths['/getFiles']['get']['x-requires-confirmation'])
        self.assertTrue(paths['/downloadCookie']['get']['x-sensitive'])
        self.assertTrue(paths['/uploadCookie']['post']['x-sensitive'])
        stream = paths['/login']['get']['responses']['200']
        self.assertIn('text/event-stream', stream['content'])
        self.assertEqual(set(stream['x-terminal-events']), {'200', '500', 'qr_error'})
        for term in ('手动扫码', 'qr_error', '非幂等', '不得自动重试', '不代表已发布'):
            self.assertIn(term, self.guide)

    def test_material_names_and_file_response(self):
        paths = self.spec['paths']
        single = paths['/upload']['post']
        saved = paths['/uploadSave']['post']
        for op in (single, saved):
            form = op['requestBody']['content']['multipart/form-data']['schema']
            self.assertEqual(form['required'], ['file'])
            self.assertEqual(form['properties']['file']['format'], 'binary')
        stored_name = single['responses']['200']['content']['application/json']['example']['data']
        record = saved['responses']['200']['content']['application/json']['example']['data']
        self.assertIsInstance(stored_name, str)
        self.assertEqual(stored_name, record['filepath'])
        self.assertNotEqual(record['filename'], record['filepath'])
        preview = paths['/getFile']['get']
        self.assertEqual(preview['parameters'][0]['name'], 'filename')
        self.assertEqual(preview['responses']['200']['content']['*/*']['schema']['format'], 'binary')

    def test_publish_request_and_account_tuple(self):
        paths = self.spec['paths']
        rows = paths['/getAccounts']['get']['responses']['200']['content']['application/json']
        fields = rows['schema']['properties']['data']['items']['prefixItems']
        self.assertEqual([field['title'] for field in fields], ['id', 'type', 'filePath', 'userName', 'status'])
        single = paths['/postVideo']['post']['requestBody']['content']['application/json']
        batch = paths['/postVideoBatch']['post']['requestBody']['content']['application/json']
        self.assertEqual(batch['schema']['type'], 'array')
        props = single['schema']['properties']
        self.assertEqual(set(props) - set(batch['schema']['items']['properties']), {'thumbnail'})
        self.assertEqual(props['dailyTimes']['items'], {'type': 'integer', 'minimum': 0, 'maximum': 23})
        self.assertTrue(props['dailyTimes']['uniqueItems'])
        self.assertEqual(props['startDays']['default'], 0)
        self.assertEqual(single['example']['accountList'], [rows['example']['data'][0][2]])
        self.assertTrue(single['example']['isDraft'])
        self.assertEqual(single['example']['type'], 2)
        self.assertFalse(single['example']['enableTimer'])
