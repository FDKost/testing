"""
core/browser/handler.py — Playwright browser wrapper

Handles: page navigation, optional login, task text extraction.
"""

from __future__ import annotations

from typing import Optional

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

from env.settings import get_settings
from core.logging import log_step, log_info, log_error


class BrowserHandler:
    """Thin async wrapper around a Playwright Chromium session."""

    def __init__(self) -> None:
        self._playwright = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None

    # ── Lifecycle ──────────────────────────────────────────────────

    async def start(self) -> None:
        cfg = get_settings()
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=cfg.headless)
        self._context = await self._browser.new_context()
        self._page = await self._context.new_page()
        log_info("Browser started")

    async def stop(self) -> None:
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()
        log_info("Browser stopped")

    # ── Page access ────────────────────────────────────────────────

    @property
    def page(self) -> Page:
        if self._page is None:
            raise RuntimeError("Browser not started — call start() first")
        return self._page

    # ── Actions ────────────────────────────────────────────────────

    async def goto(self, url: str) -> None:
        log_step("open_page", f"Navigating to {url}")
        await self.page.goto(url, wait_until="networkidle")

    async def login_if_needed(self) -> None:
        cfg = get_settings()
        if not cfg.platform_login or not cfg.platform_password:
            log_info("No credentials configured — skipping login")
            return

        if await self._is_login_page():
            log_step("open_page", "Login page detected — authenticating")
            await self.page.fill('input[type="email"]', cfg.platform_login)
            await self.page.fill('input[type="password"]', cfg.platform_password)
            await self.page.click('button[type="submit"]')
            await self.page.wait_for_load_state("networkidle")
            log_info("Login completed")

    async def _is_login_page(self) -> bool:
        try:
            return await self.page.locator('input[type="password"]').is_visible(timeout=2000)
        except Exception:
            return False

    async def extract_task_text(self) -> str:
        """Return the raw text of the assignment from the current page."""
        log_step("open_page", "Extracting task text")
        selectors = [
            ".task-description",
            ".assignment-content",
            '[data-testid="task-body"]',
            "article",
            "main",
        ]
        for sel in selectors:
            try:
                el = self.page.locator(sel).first
                if await el.is_visible(timeout=1000):
                    text = await el.inner_text()
                    if text.strip():
                        log_info(f"Task text extracted via selector '{sel}' ({len(text)} chars)")
                        return text.strip()
            except Exception:
                continue

        # Fallback: whole body
        text = await self.page.inner_text("body")
        log_info(f"Task text extracted from body ({len(text)} chars)")
        return text.strip()

    async def get_page_title(self) -> str:
        return await self.page.title()
