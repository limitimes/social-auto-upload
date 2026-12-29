import asyncio
from urllib.parse import urlsplit

from pathlib import Path
from playwright.async_api import async_playwright, Error as BrowserError

from conf import BASE_DIR, LOCAL_CHROME_HEADLESS, LOCAL_CHROME_PATH
from utils.base_social_media import set_init_script
from utils.log import tencent_logger, kuaishou_logger


def browser_launch_options():
    """登录和账号校验共用浏览器路径；未指定时由 Playwright 选择默认浏览器。"""
    options = {'headless': LOCAL_CHROME_HEADLESS}
    if LOCAL_CHROME_PATH:
        options['executable_path'] = LOCAL_CHROME_PATH
    return options


DOUYIN_UPLOAD_URL = 'https://creator.douyin.com/creator-micro/content/upload'


async def has_douyin_session(context):
    # 仅检查当前浏览器上下文中适用于创作者后台的会话是否存在，不记录其内容。
    return any(item['name'] in ('sessionid', 'sessionid_ss') and item.get('value')
               for item in await context.cookies([DOUYIN_UPLOAD_URL]))


async def douyin_page_state(page):
    url = urlsplit(page.url)
    if url.scheme != 'https' or url.hostname != 'creator.douyin.com':
        return 'pending'
    # 同一次页面快照判断扫码、二次验证和后台标识，不能把空白页或超时判为成功。
    return await page.evaluate('''() => {
        const text = document.body?.innerText || '';
        const challenge = [...document.querySelectorAll('[role=dialog] input[placeholder*=验证码], iframe[src*=captcha]')]
            .some(el => el.clientWidth > 20 && el.clientHeight > 10 && getComputedStyle(el).visibility === 'visible');
        if (challenge || /请完成安全验证|请完成身份验证|请进行验证|请完成验证|验证你的身份|请完成短信验证/.test(text)) return 'verify';
        if (/已扫码|扫码成功|请在手机上确认|请在抖音.*确认登录/.test(text)) return 'scanned';
        if (/二维码已?失效|二维码已?过期/.test(text)) return 'expired';
        if (/扫码登录|手机号登录|验证码登录/.test(text)) return 'login';
        if (/发布视频|发布作品|作品管理|内容管理|创作中心|数据概览/.test(text) ||
            document.querySelector('input[type=file][accept*=video], input.upload-input')) return 'ready';
        return 'pending';
    }''')


async def cookie_auth_douyin(account_file):
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(**browser_launch_options())
        try:
            if not Path(account_file).is_file():
                return False
            context = await browser.new_context(storage_state=account_file)
            if not await has_douyin_session(context):
                return False
            page = await context.new_page()
            await page.goto(DOUYIN_UPLOAD_URL, wait_until='domcontentloaded', timeout=30000)
            for _ in range(30):
                try:
                    state = await douyin_page_state(page)
                except BrowserError:
                    state = 'pending'
                if state == 'ready':
                    return await has_douyin_session(context)
                if state in ('login', 'expired'):
                    return False
                await asyncio.sleep(0.5)
            raise RuntimeError('Douyin account verification requires manual review')
        finally:
            await browser.close()


async def cookie_auth_tencent(account_file):
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(**browser_launch_options())
        context = await browser.new_context(storage_state=account_file)
        context = await set_init_script(context)
        # 创建一个新的页面
        page = await context.new_page()
        # 访问指定的 URL
        await page.goto("https://channels.weixin.qq.com/platform/post/create")
        try:
            await page.wait_for_selector('div.title-name:has-text("微信小店")', timeout=5000)  # 等待5秒
            tencent_logger.error("[+] 等待5秒 cookie 失效")
            return False
        except:
            tencent_logger.success("[+] cookie 有效")
            return True


async def cookie_auth_ks(account_file):
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(**browser_launch_options())
        context = await browser.new_context(storage_state=account_file)
        context = await set_init_script(context)
        # 创建一个新的页面
        page = await context.new_page()
        # 访问指定的 URL
        await page.goto("https://cp.kuaishou.com/article/publish/video")
        try:
            await page.wait_for_selector("div.names div.container div.name:text('机构服务')", timeout=5000)  # 等待5秒

            kuaishou_logger.info("[+] 等待5秒 cookie 失效")
            return False
        except:
            kuaishou_logger.success("[+] cookie 有效")
            return True


async def xhs_creator_ready(page):
    # 只检查创作页的上传控件，不选择素材或执行发布。
    await page.goto('https://creator.xiaohongshu.com/publish/publish?from=homepage&target=video',
                    wait_until='domcontentloaded', timeout=15000)
    for _ in range(24):
        url = urlsplit(page.url)
        if url.path.startswith(('/login', '/website-login')) or await page.locator('[class*="login-box"]:visible').count():
            return False
        if (url.scheme == 'https' and url.hostname == 'creator.xiaohongshu.com'
                and url.path.startswith('/publish/') and await page.locator('input.upload-input, input[type="file"][accept*="video"]').count()):
            return True
        await asyncio.sleep(0.5)
    return False


async def cookie_auth_xhs(account_file):
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(**browser_launch_options())
        try:
            context = await browser.new_context(storage_state=account_file)
            return await xhs_creator_ready(await context.new_page())
        finally:
            await browser.close()


async def check_cookie(type, file_path):
    match type:
        # 小红书
        case 1:
            return await cookie_auth_xhs(Path(BASE_DIR / "cookiesFile" / file_path))
        # 视频号
        case 2:
            return await cookie_auth_tencent(Path(BASE_DIR / "cookiesFile" / file_path))
        # 抖音
        case 3:
            return await cookie_auth_douyin(Path(BASE_DIR / "cookiesFile" / file_path))
        # 快手
        case 4:
            return await cookie_auth_ks(Path(BASE_DIR / "cookiesFile" / file_path))
        case _:
            return False

# a = asyncio.run(check_cookie(1,"3a6cfdc0-3d51-11f0-8507-44e51723d63c.json"))
# print(a)
