"""
core/logging.py — Structured + streaming logger
"""

from __future__ import annotations

import logging
import sys
from typing import Any, Optional

STEP_ICONS = {
    "open_page": "🌐",
    "analyze":   "🔍",
    "generate":  "✍️",
    "validate":  "✅",
    "fix":       "🔧",
    "push":      "📤",
    "submit":    "🎯",
    "done":      "🏁",
}

_base_logger = logging.getLogger("edu_solver")


def _icon(step: str) -> str:
    return STEP_ICONS.get(step, "▶️")


def log_step(step: str, message: str, data: Optional[Any] = None) -> None:
    icon = _icon(step)
    print(f"{icon}  [{step.upper()}] {message}", flush=True)
    if data:
        _base_logger.debug("  data=%s", data)


def log_info(message: str) -> None:
    print(f"   ℹ️  {message}", flush=True)


def log_warn(message: str) -> None:
    print(f"   ⚠️  {message}", flush=True, file=sys.stderr)


def log_error(message: str) -> None:
    print(f"   ❌ {message}", flush=True, file=sys.stderr)


def log_success(message: str) -> None:
    print(f"   ✅ {message}", flush=True)
