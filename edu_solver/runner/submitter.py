"""
runner/submitter.py — Playwright-based answer submission

Navigates to the assignment page and fills in the repository URL.
"""

from __future__ import annotations

from core.browser.handler import BrowserHandler
from core.logging import log_step, log_info, log_error
from models.state import RunState, SubmitStatus


class Submitter:
    """Posts the solution repository URL back to the platform."""

    def __init__(self, browser: BrowserHandler) -> None:
        self._browser = browser

    async def submit(self, state: RunState) -> RunState:
        if not state.repository_url:
            log_error("No repository URL to submit")
            state.submission_status = SubmitStatus.submit_failed
            return state

        log_step("submit", f"Submitting answer: {state.repository_url}")
        page = self._browser.page

        try:
            await self._browser.goto(state.assignment_url)
            await self._browser.login_if_needed()

            # Select "link" submission type
            await self._click_any(
                page,
                [
                    'label:has-text("Ссылка")',
                    'label:has-text("Link")',
                    '[data-submit-type="link"]',
                    'input[value="link"]',
                ],
            )

            # Fill in repo URL
            await self._fill_any(
                page,
                [
                    'input[name="repository_url"]',
                    'input[placeholder*="github"]',
                    'input[type="url"]',
                    '[data-field="answer"]',
                ],
                state.repository_url,
            )

            # Submit
            await self._click_any(
                page,
                [
                    'button[type="submit"]',
                    'button:has-text("Отправить")',
                    'button:has-text("Submit")',
                    '[data-action="submit"]',
                ],
            )

            await page.wait_for_load_state("networkidle")
            state.submission_status = SubmitStatus.submitted
            state.add_log("Submission successful")
            log_step("submit", "✅ Submitted successfully")

        except Exception as exc:
            log_error(f"Submission failed: {exc}")
            state.submission_status = SubmitStatus.submit_failed
            state.last_error = str(exc)
            state.add_log(f"Submission failed: {exc}", level="error")

        return state

    # ── Helpers ────────────────────────────────────────────────────

    @staticmethod
    async def _click_any(page, selectors: list[str]) -> None:
        for sel in selectors:
            try:
                loc = page.locator(sel).first
                if await loc.is_visible(timeout=1500):
                    await loc.click()
                    return
            except Exception:
                continue
        raise RuntimeError(f"Could not find clickable element from {selectors}")

    @staticmethod
    async def _fill_any(page, selectors: list[str], value: str) -> None:
        for sel in selectors:
            try:
                loc = page.locator(sel).first
                if await loc.is_visible(timeout=1500):
                    await loc.fill(value)
                    return
            except Exception:
                continue
        raise RuntimeError(f"Could not find input element from {selectors}")
