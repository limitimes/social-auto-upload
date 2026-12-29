"""验证旧版 Web 的浏览器路径传递和登录异常通知，不接触真实账号。"""
import asyncio
import unittest
from importlib.util import find_spec
from queue import Queue
from unittest.mock import AsyncMock, MagicMock, patch


@unittest.skipUnless(all(find_spec(name) for name in ('playwright', 'xhs', 'flask', 'flask_cors')),
                     'Legacy Web dependencies are not installed')
class WebBrowserLaunchTests(unittest.TestCase):
    def test_login_and_check_use_configured_browser(self):
        from myUtils import auth, login

        for module, handlers in (
            (login, [login.get_tencent_cookie, login.get_ks_cookie, login.xiaohongshu_cookie_gen, login.douyin_cookie_gen]),
            (auth, [auth.cookie_auth_tencent, auth.cookie_auth_ks, auth.cookie_auth_xhs, auth.cookie_auth_douyin]),
        ):
            for handler in handlers:
                with self.subTest(handler=handler.__name__), patch.object(module, 'async_playwright') as driver, \
                        patch.object(auth, 'LOCAL_CHROME_PATH', 'test/chrome.exe'), \
                        patch.object(auth, 'LOCAL_CHROME_HEADLESS', False):
                    browser_type = MagicMock()
                    browser_type.launch = AsyncMock(side_effect=RuntimeError('Stop before opening a browser'))
                    driver.return_value.__aenter__.return_value.chromium = browser_type
                    args = ('test', Queue()) if module is login else ('test.json',)
                    with self.assertRaisesRegex(RuntimeError, 'Stop before opening'):
                        asyncio.run(handler(*args))
                    browser_type.launch.assert_awaited_once()
                    options = browser_type.launch.await_args.kwargs
                    self.assertEqual(options['executable_path'], 'test/chrome.exe')
                    self.assertIs(options['headless'], False)

    def test_empty_path_uses_playwright_default(self):
        from myUtils import auth, login

        with patch.object(auth, 'LOCAL_CHROME_PATH', ''):
            self.assertNotIn('executable_path', auth.browser_launch_options())
            self.assertNotIn('executable_path', login.get_browser_options())

    def test_xhs_switch_and_extract_visible_qr_without_global_index(self):
        import base64
        import io
        import segno
        from myUtils import login

        png = io.BytesIO()
        segno.make_qr('local-test-only').save(png, kind='png', scale=8)
        source = 'data:image/png;base64,' + base64.b64encode(png.getvalue()).decode('ascii')

        async def scenario():
            async with login.async_playwright() as pw:
                browser = await pw.chromium.launch(**{**login.browser_launch_options(), 'headless': True})
                try:
                    page = await browser.new_page()
                    await page.set_content('''<div class="login-box-container">
                        <span>短信登录</span><img style="width:64px;height:64px;cursor:pointer" />
                        <div hidden>APP扫一扫登录<canvas width="150" height="150"></canvas><img width="180" /></div>
                        </div>''')
                    await page.evaluate('''src => {
                        const box = document.querySelector('.login-box-container');
                        box.querySelector('img').onclick = () => {
                            box.querySelector('span').remove();
                            box.querySelector('div').hidden = false;
                            setTimeout(() => box.querySelector(':scope > div > img').src = src, 100);
                        };
                    }''', source)
                    image = await asyncio.wait_for(login._xhs_qr_image(page), timeout=5)
                    self.assertTrue(image.startswith('data:image/png;base64,'))
                    self.assertTrue(login._has_qr_pattern(image))
                    await page.set_content(f'<div class="login-box-container"><div hidden>扫一扫</div>'
                                           f'<span>APP扫一扫登录</span><img width="180" src="{source}"></div>')
                    self.assertTrue(login._has_qr_pattern(await asyncio.wait_for(login._xhs_qr_image(page), 3)))
                    await page.set_content('<div class="login-box-container">扫码登录<canvas></canvas></div>')
                    await page.evaluate('''async src => {
                        const img = new Image(); img.src = src; await img.decode();
                        const canvas = document.querySelector('canvas');
                        canvas.width = canvas.height = img.width;
                        canvas.getContext('2d').drawImage(img, 0, 0);
                    }''', source)
                    self.assertTrue(login._has_qr_pattern(await asyncio.wait_for(login._xhs_qr_image(page), 4)))
                    from myUtils.auth import xhs_creator_ready
                    await page.route('**/*', lambda route: route.fulfill(content_type='text/html', body='<input class="upload-input" type="file">'))
                    self.assertTrue(await xhs_creator_ready(page))
                    await page.set_content('<p>当前网络存在风险，请切换可靠网络后重试</p>')
                    with self.assertRaisesRegex(login.XhsLoginError, 'xhs_network'):
                        await asyncio.wait_for(login._xhs_qr_image(page), 3)
                finally:
                    await browser.close()

        asyncio.run(scenario())

    def test_xhs_missing_qr_keeps_only_visible_window_open(self):
        from myUtils import login
        from threading import Event
        for headed in (True, False):
            with self.subTest(headed=headed), patch.object(login, 'async_playwright') as driver, \
                    patch.object(login, '_xhs_qr_image', AsyncMock(side_effect=asyncio.TimeoutError)), \
                    patch.object(login, '_check_xhs_login_error', AsyncMock()), \
                    patch.object(login, 'browser_launch_options', return_value={'headless': True}):
                browser = AsyncMock()
                launch = AsyncMock(return_value=browser)
                driver.return_value.__aenter__.return_value.chromium.launch = launch
                page = browser.new_context.return_value.new_page.return_value
                page.url = 'https://creator.xiaohongshu.com/login'
                page.is_closed = MagicMock(return_value=False)
                cancelled = Event()
                queue = Queue()
                with patch.object(login.asyncio, 'sleep', AsyncMock(side_effect=lambda _: cancelled.set())):
                    asyncio.run(login.xiaohongshu_cookie_gen('test', queue, headed=headed, cancelled=cancelled))
                self.assertIs(launch.await_args.kwargs['headless'], not headed)
                self.assertEqual(queue.get_nowait(), ('login_progress', 'xhs_manual' if headed else 'xhs_qr_missing'))
                if not headed:
                    self.assertEqual(queue.get_nowait(), 'qr_error')
                self.assertTrue(queue.empty())
                browser.new_context.return_value.storage_state.assert_not_awaited()
                browser.close.assert_awaited_once()

    def test_xhs_manual_confirmation_requires_creator_access(self):
        from myUtils import login
        with patch.object(login, 'async_playwright') as driver, \
                patch.object(login, '_xhs_qr_image', AsyncMock(side_effect=asyncio.TimeoutError)), \
                patch.object(login, '_check_xhs_login_error', AsyncMock()), \
                patch.object(login, 'xhs_creator_ready', AsyncMock(return_value=False)) as verify:
            browser = AsyncMock()
            driver.return_value.__aenter__.return_value.chromium.launch = AsyncMock(return_value=browser)
            context = browser.new_context.return_value
            page, probe = AsyncMock(), AsyncMock()
            context.new_page.side_effect = [page, probe]
            page.url = 'https://creator.xiaohongshu.com/home'
            page.locator = MagicMock()
            page.locator.return_value.count = AsyncMock(return_value=0)
            queue = Queue()
            asyncio.run(login.xiaohongshu_cookie_gen('test', queue, headed=True))
            verify.assert_awaited_once_with(probe)
            self.assertEqual(list(queue.queue), [('login_progress', 'xhs_manual'),
                                                 ('login_progress', 'xhs_unverified'), '500'])
            context.storage_state.assert_not_awaited()

    def test_xhs_error_never_stores_session(self):
        from myUtils import login
        with patch.object(login, 'async_playwright') as driver, patch.object(login, '_xhs_qr_image',
                AsyncMock(side_effect=login.XhsLoginError('xhs_network'))):
            browser = AsyncMock()
            driver.return_value.__aenter__.return_value.chromium.launch = AsyncMock(return_value=browser)
            queue = Queue()
            asyncio.run(login.xiaohongshu_cookie_gen('test', queue, headed=True))
            self.assertEqual(queue.get_nowait(), ('login_progress', 'xhs_network'))
            self.assertEqual(queue.get_nowait(), 'qr_error')
            browser.new_context.return_value.storage_state.assert_not_awaited()
            browser.close.assert_awaited_once()

    def test_tencent_qr_uses_visible_image_not_relative_path(self):
        from myUtils.login import _tencent_qr_image

        page = MagicMock()
        frame = page.frame_locator.return_value.first
        image = frame.locator.return_value.first
        image.wait_for = AsyncMock()
        image.get_attribute = AsyncMock(return_value='/connect/qrcode/example')
        image.evaluate = AsyncMock(return_value='data:image/png;base64,cG5n')
        self.assertEqual(asyncio.run(_tencent_qr_image(page)), 'data:image/png;base64,cG5n')
        self.assertIn('qrconnect', page.frame_locator.call_args.args[0])
        self.assertIn('img.js_qrcode_img:visible', frame.locator.call_args.args[0])
        image.get_attribute.assert_not_awaited()
        image.evaluate.return_value = None
        image.screenshot = AsyncMock(return_value=b'png')
        self.assertEqual(asyncio.run(_tencent_qr_image(page)), 'data:image/png;base64,cG5n')
        image.screenshot.assert_awaited_once()

    def test_douyin_progress_and_sse_cancellation(self):
        import threading
        import sau_backend

        queue = Queue()
        queue.put(('login_progress', 'scanned'))
        cancelled = threading.Event()
        stream = sau_backend.sse_stream(queue, cancelled)
        self.assertEqual(next(stream), 'event: login_progress\ndata: scanned\n\n')
        stream.close()
        self.assertTrue(cancelled.is_set())

    def test_douyin_waits_for_session_and_creator_page(self):
        from myUtils import login
        from threading import Event

        page = MagicMock()
        page.is_closed.return_value = False
        page.url = 'https://creator.douyin.com/'
        context = MagicMock(pages=[page])
        queue = Queue()
        with patch.object(login, 'douyin_page_state', AsyncMock(side_effect=['scanned', 'verify', 'ready', 'ready'])), \
                patch.object(login, 'has_douyin_session', AsyncMock(side_effect=[False, True, False, True])), \
                patch.object(login.asyncio, 'sleep', AsyncMock()):
            self.assertEqual(asyncio.run(login._wait_douyin_session(context, queue, None)), 'ready')
        self.assertEqual(queue.get_nowait(), ('login_progress', 'scanned'))
        self.assertEqual(queue.get_nowait(), ('login_progress', 'verify'))
        context.pages = [page, page]
        with patch.object(login, 'douyin_page_state', AsyncMock(side_effect=['login', 'ready'])), \
                patch.object(login, 'has_douyin_session', AsyncMock(return_value=True)):
            self.assertEqual(asyncio.run(login._wait_douyin_session(context, queue, None)), 'ready')
        cancel = Event()
        cancel.set()
        self.assertEqual(asyncio.run(login._wait_douyin_session(context, queue, cancel)), 'cancelled')
        self.assertEqual(asyncio.run(login._wait_douyin_session(context, queue, None, timeout=0)), 'timeout')

    def test_douyin_hidden_verification_frame_and_same_page_login(self):
        from myUtils import auth

        async def scenario():
            async with auth.async_playwright() as pw:
                browser = await pw.chromium.launch(**{**auth.browser_launch_options(), 'headless': True})
                try:
                    page = await browser.new_page()
                    await page.route('**/*', lambda route: route.fulfill(content_type='text/html; charset=utf-8', body='扫码登录'))
                    await page.goto('https://creator.douyin.com/')
                    await page.set_content('<p>扫码登录</p><iframe src="/captcha" style="display:none"></iframe>')
                    self.assertEqual(await auth.douyin_page_state(page), 'login')
                    await page.locator('iframe').evaluate("el => el.style.display = 'block'")
                    self.assertEqual(await auth.douyin_page_state(page), 'verify')
                    await page.set_content('<p>扫码成功，请在手机上确认</p>')
                    self.assertEqual(await auth.douyin_page_state(page), 'scanned')
                    await page.set_content('<nav>作品管理</nav>')
                    self.assertEqual(await auth.douyin_page_state(page), 'ready')
                    await page.set_content('<p>二维码已过期</p>')
                    self.assertEqual(await auth.douyin_page_state(page), 'expired')
                finally:
                    await browser.close()

        asyncio.run(scenario())

    def test_douyin_commit_only_after_verified_snapshot(self):
        from myUtils import login
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from contextlib import closing
        import sqlite3

        with TemporaryDirectory() as tmp, patch.object(login, 'BASE_DIR', Path(tmp)):
            root = Path(tmp)
            (root / 'db').mkdir()
            db = root / 'db' / 'database.db'
            context = AsyncMock()
            context.storage_state.return_value = {'cookies': []}
            self.assertEqual(asyncio.run(login._save_douyin_account(context, 'test', None)), 'invalid_session')
            context.storage_state.return_value = {'cookies': [dict(name='sessionid', domain='.douyin.com', value='test')]}
            with self.assertRaises(sqlite3.OperationalError):
                asyncio.run(login._save_douyin_account(context, 'test', None))
            self.assertFalse(list((root / 'cookiesFile').glob('*.json')))
            with closing(sqlite3.connect(db)) as conn:
                conn.execute('CREATE TABLE user_info (type, filePath, userName, status)')
                self.assertEqual(asyncio.run(login._save_douyin_account(context, 'test', None)), 'saved')
                row = conn.execute('SELECT type, userName, status, filePath FROM user_info').fetchone()
                self.assertEqual(row[:3], (3, 'test', 1))
                self.assertTrue((root / 'cookiesFile' / row[3]).is_file())

    def test_launch_error_reports_failure_and_ends_stream(self):
        import sau_backend

        with patch.object(sau_backend, 'get_tencent_cookie', side_effect=RuntimeError('Launch failed')), \
                self.assertLogs(sau_backend.app.logger, level='ERROR'):
            queue = Queue()
            sau_backend.run_async_function('2', 'test', queue)
        self.assertEqual(queue.get_nowait(), '500')
        for status in ('200', '500', 'qr_error'):
            queue = Queue()
            queue.put('image')
            queue.put(status)
            queue.put('unexpected')
            stream = sau_backend.sse_stream(queue)
            self.assertEqual(next(stream), 'data: image\n\n')
            self.assertEqual(next(stream), f'data: {status}\n\n')
            with self.assertRaises(StopIteration):
                next(stream)
