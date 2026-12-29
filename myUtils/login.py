import asyncio
import base64
import json
import sqlite3
from contextlib import closing
from urllib.parse import urlsplit

from playwright.async_api import async_playwright, Error as BrowserError

from myUtils.auth import (check_cookie, browser_launch_options, douyin_page_state,
                          has_douyin_session, DOUYIN_UPLOAD_URL, xhs_creator_ready)
from utils.base_social_media import set_init_script
import uuid
from pathlib import Path
from conf import BASE_DIR

# 保留抖音原有的启动参数。
def get_browser_options():
    options = {
        **browser_launch_options(),
        'args': [
            '--disable-blink-features=AutomationControlled',  # 核心防爬屏蔽：去掉 window.navigator.webdriver 标签
            '--lang=zh-CN',
            '--disable-infobars',
            '--start-maximized'
        ]
    }
    return options

async def _wait_douyin_session(context, status_queue, cancelled, timeout=200):
    # 登录可在原页面原地完成，也可能打开新标签；不能只监听一次跳转。
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    previous = None
    probe_started = False
    session_since = None
    while loop.time() < deadline:
        if cancelled and cancelled.is_set():
            return 'cancelled'
        pages = [page for page in context.pages if not page.is_closed()]
        if not pages:
            return 'closed'
        states = set()
        for page in pages:
            try:
                states.add(await douyin_page_state(page))
            except BrowserError:
                # 跳转期间执行环境会被浏览器替换，下一次检查重新获取页面。
                continue
        session = await has_douyin_session(context)
        if session and 'ready' in states and 'verify' not in states:
            return 'ready'
        if 'verify' in states:
            stage = 'verify'
        elif session:
            stage = 'checking'
            # 平台确认后原页有时仍停在扫码界面；在同一会话打开后台核实。
            if session_since is None:
                session_since = loop.time()
            if not probe_started and loop.time() - session_since >= 3:
                probe_started = True
                probe = await context.new_page()
                try:
                    await probe.goto(DOUYIN_UPLOAD_URL, wait_until='domcontentloaded', timeout=15000)
                except BrowserError:
                    print('Douyin creator page is still loading')
        elif 'scanned' in states:
            stage = 'scanned'
        elif 'expired' in states:
            return 'expired'
        else:
            stage = 'waiting'
        if stage != previous and stage != 'waiting':
            status_queue.put(('login_progress', stage))
            print(f'Douyin login stage: {stage}')
        previous = stage
        await asyncio.sleep(0.75)
    return 'timeout'


async def _save_douyin_account(context, name, cancelled):
    folder = BASE_DIR / 'cookiesFile'
    folder.mkdir(exist_ok=True)
    path = folder / f'{uuid.uuid4()}.json'
    # 先确认会话快照完整，数据库提交失败时不保留本次新建的会话文件。
    state = await context.storage_state()
    if not any(c.get('name') in ('sessionid', 'sessionid_ss') and c.get('value')
               and c.get('domain', '').lstrip('.') in ('douyin.com', 'creator.douyin.com')
               for c in state.get('cookies', [])):
        return 'invalid_session'
    if cancelled and cancelled.is_set():
        return 'cancelled'
    with closing(sqlite3.connect(BASE_DIR / 'db' / 'database.db')) as conn:
        with path.open('x', encoding='utf-8') as stream:
            try:
                json.dump(state, stream, ensure_ascii=False)
                stream.flush()
                conn.execute('INSERT INTO user_info (type, filePath, userName, status) VALUES (?, ?, ?, ?)',
                             (3, path.name, name, 1))
                conn.commit()
            except Exception:
                stream.close()
                path.unlink(missing_ok=True)
                raise
    return 'saved'


async def douyin_cookie_gen(id, status_queue, *, headed=False, cancelled=None):
    async with async_playwright() as playwright:
        options = get_browser_options()
        if headed:
            options['headless'] = False
        browser = await playwright.chromium.launch(**options)
        try:
            context = await browser.new_context()
            page = await context.new_page()
            try:
                await page.goto('https://creator.douyin.com/', wait_until='domcontentloaded', timeout=18000)
                image = page.locator('img[aria-label="二维码"]:visible, img[alt="二维码"]:visible, '
                                     '#animate_qrcode_container img:visible, [class*="scan_qrcode_login_content"] img:visible').first
                src = await image.get_attribute('src', timeout=18000)
                if not src or not src.startswith('data:image/'):
                    src = 'data:image/png;base64,' + base64.b64encode(await image.screenshot(timeout=4000)).decode('ascii')
            except BrowserError:
                status_queue.put('qr_error')
                return
            status_queue.put(src)
            result = await _wait_douyin_session(context, status_queue, cancelled)
            if result == 'ready':
                status_queue.put(('login_progress', 'saving'))
                try:
                    result = await _save_douyin_account(context, id, cancelled)
                except (OSError, sqlite3.Error):
                    result = 'save_failed'
            print(f'Douyin login result: {result}')
            if result == 'saved':
                status_queue.put('200')
            elif result != 'cancelled':
                status_queue.put(('login_progress', result))
                status_queue.put('500')
        finally:
            await browser.close()


async def _tencent_qr_image(page):
    """从当前微信登录会话读取可见二维码，不把相对路径或登录凭据写入日志。"""
    frame = page.frame_locator('iframe[src*="qrconnect"]:visible, iframe[src*="login-for-iframe"]:visible').first
    image = frame.locator('img.js_qrcode_img:visible, img.qrcode:visible, img[src*="/connect/qrcode/"]:visible').first
    await image.wait_for(state='visible', timeout=15000)
    return await _qr_image_data(image)


async def _qr_image_data(image):
    # 直接读取当前页面已渲染的像素，避免二次请求更换登录会话。
    data = await image.evaluate('''async img => {
        if (img instanceof HTMLCanvasElement) return img.toDataURL('image/png');
        await img.decode();
        const canvas = document.createElement('canvas');
        canvas.width = img.naturalWidth;
        canvas.height = img.naturalHeight;
        canvas.getContext('2d').drawImage(img, 0, 0);
        try {
            return canvas.toDataURL('image/png');
        } catch (error) {
            if (error.name !== 'SecurityError') throw error;
            return null;
        }
    }''')
    if data:
        return data
    # 跨域图片无法从画布导出时，仅截取二维码元素。
    png = await image.screenshot(type='png', timeout=5000)
    return 'data:image/png;base64,' + base64.b64encode(png).decode('ascii')


# 视频号登录
async def get_tencent_cookie(id,status_queue):
    url_changed_event = asyncio.Event()
    async def on_url_change():
        # 检查是否是主框架的变化
        if page.url != original_url:
            url_changed_event.set()

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(**browser_launch_options(), args=['--lang en-GB'])
        # Setup context however you like.
        context = await browser.new_context()  # Pass any options
        # Pause the page, and start recording manually.
        context = await set_init_script(context)
        page = await context.new_page()
        try:
            await page.goto('https://channels.weixin.qq.com', wait_until='domcontentloaded', timeout=15000)
            qr_image = await asyncio.wait_for(_tencent_qr_image(page), timeout=20)
        except Exception as exc:
            print(f'WeChat Channels QR load failed: {type(exc).__name__}')
            status_queue.put('qr_error')
            await browser.close()
            return

        # 初始重定向结束后才监听扫码跳转，避免误判登录成功。
        original_url = page.url
        page.on('framenavigated',
                lambda frame: asyncio.create_task(on_url_change()) if frame == page.main_frame else None)
        status_queue.put(qr_image)

        try:
            # 等待 URL 变化或超时
            await asyncio.wait_for(url_changed_event.wait(), timeout=200)  # 最多等待 200 秒
            print("监听页面跳转成功")
        except asyncio.TimeoutError:
            status_queue.put("500")
            print("监听页面跳转超时")
            await page.close()
            await context.close()
            await browser.close()
            return None
        uuid_v1 = uuid.uuid1()
        print(f"UUID v1: {uuid_v1}")
        # 确保cookiesFile目录存在
        cookies_dir = Path(BASE_DIR / "cookiesFile")
        cookies_dir.mkdir(exist_ok=True)
        await context.storage_state(path=cookies_dir / f"{uuid_v1}.json")
        result = await check_cookie(2,f"{uuid_v1}.json")
        if not result:
            status_queue.put("500")
            await page.close()
            await context.close()
            await browser.close()
            return None
        await page.close()
        await context.close()
        await browser.close()

        with sqlite3.connect(Path(BASE_DIR / "db" / "database.db")) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                                INSERT INTO user_info (type, filePath, userName, status)
                                VALUES (?, ?, ?, ?)
                                ''', (2, f"{uuid_v1}.json", id, 1))
            conn.commit()
            print("✅ 用户状态已记录")
        status_queue.put("200")

# 快手登录
async def get_ks_cookie(id,status_queue):
    url_changed_event = asyncio.Event()
    async def on_url_change():
        # 检查是否是主框架的变化
        if page.url != original_url:
            url_changed_event.set()
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(**browser_launch_options(), args=['--lang en-GB'])
        # Setup context however you like.
        context = await browser.new_context()  # Pass any options
        context = await set_init_script(context)
        # Pause the page, and start recording manually.
        page = await context.new_page()
        await page.goto("https://cp.kuaishou.com")

        # 定位并点击“立即登录”按钮（类型为 link）
        await page.get_by_role("link", name="立即登录").click()
        await page.get_by_text("扫码登录").click()
        img_locator = page.get_by_role("img", name="qrcode")
        # 获取 src 属性值
        src = await img_locator.get_attribute("src")
        original_url = page.url
        print("✅ 图片地址:", src)
        status_queue.put(src)
        # 监听页面的 'framenavigated' 事件，只关注主框架的变化
        page.on('framenavigated',
                lambda frame: asyncio.create_task(on_url_change()) if frame == page.main_frame else None)

        try:
            # 等待 URL 变化或超时
            await asyncio.wait_for(url_changed_event.wait(), timeout=200)  # 最多等待 200 秒
            print("监听页面跳转成功")
        except asyncio.TimeoutError:
            status_queue.put("500")
            print("监听页面跳转超时")
            await page.close()
            await context.close()
            await browser.close()
            return None
        uuid_v1 = uuid.uuid1()
        print(f"UUID v1: {uuid_v1}")
        # 确保cookiesFile目录存在
        cookies_dir = Path(BASE_DIR / "cookiesFile")
        cookies_dir.mkdir(exist_ok=True)
        await context.storage_state(path=cookies_dir / f"{uuid_v1}.json")
        result = await check_cookie(4, f"{uuid_v1}.json")
        if not result:
            status_queue.put("500")
            await page.close()
            await context.close()
            await browser.close()
            return None
        await page.close()
        await context.close()
        await browser.close()

        with sqlite3.connect(Path(BASE_DIR / "db" / "database.db")) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                                        INSERT INTO user_info (type, filePath, userName, status)
                                        VALUES (?, ?, ?, ?)
                                        ''', (4, f"{uuid_v1}.json", id, 1))
            conn.commit()
            print("✅ 用户状态已记录")
        status_queue.put("200")

class XhsLoginError(Exception):
    """只向前端返回固定错误码，不回传登录页内容。"""


async def _check_xhs_login_error(page):
    if page.is_closed():
        raise XhsLoginError('xhs_closed')
    if await page.get_by_text('当前网络存在风险', exact=False).filter(visible=True).count():
        raise XhsLoginError('xhs_network')
    if urlsplit(page.url).path.startswith('/website-login/error'):
        # 错误页先发生跳转，随后由前端渲染具体原因。
        try:
            await page.get_by_text('当前网络存在风险', exact=False).first.wait_for(timeout=1800)
        except BrowserError:
            raise XhsLoginError('xhs_unavailable') from None
        raise XhsLoginError('xhs_network')


def _has_qr_pattern(data):
    # 只检测二维码轮廓，排除入口图标、加载动画和装饰图，不解析登录内容。
    import cv2
    import numpy as np
    raw = base64.b64decode(data.split(',', 1)[1])
    pixels = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_GRAYSCALE)
    return pixels is not None and cv2.QRCodeDetector().detect(pixels)[0]


async def _xhs_qr_image(page, cancelled=None):
    box = page.locator('.login-box-container:visible, [class*="login-box"]:visible').first
    switched = False
    while True:
        if cancelled and cancelled.is_set():
            return None
        await _check_xhs_login_error(page)
        if await box.is_visible():
            # 先识别登录区域中的图形，隐藏的重复文案或标题变更不应挡住有效二维码。
            for image in await box.locator('img:visible, canvas:visible').all():
                ready = await image.evaluate('''e => e.clientWidth >= 96 && e.clientHeight >= 96 &&
                    Math.abs(e.clientWidth - e.clientHeight) <= 12 &&
                    (e.tagName === 'CANVAS' || (e.complete && e.naturalWidth >= 96))''', timeout=1500)
                if ready:
                    data = await _qr_image_data(image)
                    if await asyncio.to_thread(_has_qr_pattern, data):
                        return data
            scan = await box.get_by_text('扫一扫', exact=False).filter(visible=True).count()
            if not scan and not switched and await box.get_by_text('短信登录', exact=False).filter(visible=True).count():
                switch = box.locator('img.css-wemwzq:visible, [title*="扫码"]:visible, [aria-label*="扫码"]:visible').first
                if not await switch.is_visible():
                    icons = box.locator('img:visible')
                    if await icons.count() == 1 and await icons.first.evaluate('e => e.width <= 80 && getComputedStyle(e).cursor === "pointer"'):
                        switch = icons.first
                if await switch.is_visible():
                    await switch.click(timeout=3000)
                    switched = True
        await asyncio.sleep(0.35)


async def xiaohongshu_cookie_gen(id, status_queue, *, headed=False, cancelled=None):
    options = browser_launch_options()
    if headed:
        options['headless'] = False
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(**options)
        try:
            context = await browser.new_context()
            page = await context.new_page()
            try:
                response = await page.goto('https://creator.xiaohongshu.com/login', wait_until='domcontentloaded', timeout=15000)
            except BrowserError:
                await _check_xhs_login_error(page)
                raise XhsLoginError('xhs_page_error') from None
            if response is None or not response.ok:
                await _check_xhs_login_error(page)
                raise XhsLoginError('xhs_unavailable')
            try:
                image = await asyncio.wait_for(_xhs_qr_image(page, cancelled), timeout=10 if headed else 20)
            except (BrowserError, asyncio.TimeoutError) as exc:
                if cancelled and cancelled.is_set():
                    return
                await _check_xhs_login_error(page)
                print(f'XHS QR capture failed: {type(exc).__name__}')
                if not headed:
                    raise XhsLoginError('xhs_qr_missing') from None
                # 仅同步图片失败时保留原窗口，继续等待本人授权，不重开登录页。
                status_queue.put(('login_progress', 'xhs_manual'))
            else:
                if not image:
                    return
                status_queue.put(image)
            deadline = asyncio.get_running_loop().time() + 200
            while asyncio.get_running_loop().time() < deadline:
                if cancelled and cancelled.is_set():
                    return
                await _check_xhs_login_error(page)
                url = urlsplit(page.url)
                if (url.scheme == 'https' and url.hostname == 'creator.xiaohongshu.com'
                        and not url.path.startswith(('/login', '/website-login'))
                        and not await page.locator('[class*="login-box"]:visible').count()):
                    break
                await asyncio.sleep(0.75)
            else:
                status_queue.put(('login_progress', 'xhs_timeout'))
                status_queue.put('500')
                return
            # 只在当前扫码会话确认创作页可用之后保存，不把错误页跳转当作授权成功。
            probe = await context.new_page()
            if not await xhs_creator_ready(probe):
                await _check_xhs_login_error(probe)
                status_queue.put(('login_progress', 'xhs_unverified'))
                status_queue.put('500')
                return
            if cancelled and cancelled.is_set():
                return
            folder = BASE_DIR / 'cookiesFile'
            folder.mkdir(exist_ok=True)
            path = folder / f'{uuid.uuid4()}.json'
            with closing(sqlite3.connect(BASE_DIR / 'db' / 'database.db')) as conn:
                conn.execute('INSERT INTO user_info (type, filePath, userName, status) VALUES (?, ?, ?, ?)',
                             (1, path.name, id, 1))
                await context.storage_state(path=path)
                conn.commit()
            status_queue.put('200')
        except XhsLoginError as exc:
            status_queue.put(('login_progress', str(exc)))
            status_queue.put('qr_error')
        finally:
            await browser.close()
