"""Playwright浏览器封装"""

import asyncio
import json
import logging
from pathlib import Path
from typing import Optional

from playwright.async_api import async_playwright, Browser, Page, Playwright

logger = logging.getLogger(__name__)

# User-Agent列表，用于轮换
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
]


class BrowserManager:
    """浏览器管理器"""

    def __init__(
        self,
        headless: bool = True,
        user_agent: Optional[str] = None,
        cookies_path: str = "cookies.json",
    ):
        self.headless = headless
        self.user_agent = user_agent or USER_AGENTS[0]
        self.cookies_path = Path(cookies_path)
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None

    async def init(self):
        """初始化浏览器"""
        logger.info("初始化Playwright浏览器...")
        self.playwright = await async_playwright().start()

        # 启动Chromium浏览器
        self.browser = await self.playwright.chromium.launch(
            headless=self.headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
            ],
        )

        # 创建浏览器上下文
        context = await self.browser.new_context(
            user_agent=self.user_agent,
            viewport={"width": 1920, "height": 1080},
            locale="zh-CN",
        )

        # 加载cookies
        await self._load_cookies(context)

        # 创建页面
        self.page = await context.new_page()

        # 设置默认超时
        self.page.set_default_timeout(30000)

        logger.info("浏览器初始化完成")

    async def _load_cookies(self, context):
        """加载cookies"""
        if self.cookies_path.exists():
            try:
                with open(self.cookies_path, "r", encoding="utf-8") as f:
                    cookies = json.load(f)
                await context.add_cookies(cookies)
                logger.info(f"已加载cookies: {self.cookies_path}")
            except Exception as e:
                logger.warning(f"加载cookies失败: {e}")
        else:
            logger.warning(f"Cookies文件不存在: {self.cookies_path}")

    async def save_cookies(self):
        """保存cookies"""
        if self.page is None:
            return

        try:
            cookies = await self.context.cookies()
            with open(self.cookies_path, "w", encoding="utf-8") as f:
                json.dump(cookies, f, ensure_ascii=False, indent=2)
            logger.info(f"已保存cookies: {self.cookies_path}")
        except Exception as e:
            logger.warning(f"保存cookies失败: {e}")

    @property
    def context(self):
        """获取浏览器上下文"""
        return self.page.context

    async def navigate(self, url: str, wait_until: str = "domcontentloaded", timeout: int = 60000):
        """导航到URL"""
        logger.info(f"导航到: {url}")
        try:
            await self.page.goto(url, wait_until=wait_until, timeout=timeout)
        except Exception as e:
            logger.warning(f"导航超时，尝试继续: {e}")
            # 超时后等待一下让页面加载
            await asyncio.sleep(2)

    async def wait_for_selector(self, selector: str, timeout: int = 30000):
        """等待元素出现"""
        await self.page.wait_for_selector(selector, timeout=timeout)

    async def click(self, selector: str):
        """点击元素"""
        await self.page.click(selector)

    async def scroll_down(self, amount: int = 500):
        """向下滚动"""
        await self.page.evaluate(f"window.scrollBy(0, {amount})")

    async def close(self):
        """关闭浏览器"""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
        logger.info("浏览器已关闭")


async def get_browser(
    headless: bool = True,
    cookies_path: str = "cookies.json",
) -> BrowserManager:
    """获取浏览器管理器实例"""
    manager = BrowserManager(headless=headless, cookies_path=cookies_path)
    await manager.init()
    return manager
