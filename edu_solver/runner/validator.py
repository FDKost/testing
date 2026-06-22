"""
runner/validator.py — Static analysis + test runner

Checks generated code via: node syntax check, eslint, tsc, npm test.
"""

from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path
from typing import Optional

from core.logging import log_step, log_info, log_warn
from models.state import RunState, ValidationResult


class CodeValidator:
    """Runs a series of validation checks against generated code."""

    def __init__(self, solution_dir: Optional[Path] = None) -> None:
        self._dir = solution_dir or Path("./solution")

    async def validate(self, state: RunState) -> RunState:
        log_step("validate", "Running validation checks")

        errors: list[str] = []
        warnings: list[str] = []
        outputs: list[str] = []

        # 1. Node syntax check
        node_ok, node_out = await self._node_check()
        outputs.append(node_out)
        if not node_ok:
            errors.append(f"[node] {node_out}")

        # 2. ESLint (best-effort)
        if shutil.which("eslint"):
            lint_ok, lint_out = await self._eslint_check()
            outputs.append(lint_out)
            if not lint_ok:
                warnings.append(f"[eslint] {lint_out}")
        else:
            log_warn("eslint not found — skipping")

        # 3. TypeScript (best-effort)
        if shutil.which("tsc"):
            tsc_ok, tsc_out = await self._tsc_check()
            outputs.append(tsc_out)
            if not tsc_ok:
                errors.append(f"[tsc] {tsc_out}")
        else:
            log_warn("tsc not found — skipping")

        # 4. npm test (best-effort)
        if (self._dir / "package.json").exists():
            pkg = json.loads((self._dir / "package.json").read_text())
            if pkg.get("scripts", {}).get("test"):
                test_ok, test_out = await self._npm_test()
                outputs.append(test_out)
                if not test_ok:
                    errors.append(f"[npm test] {test_out}")

        passed = len(errors) == 0
        state.validation_results = ValidationResult(
            passed=passed,
            errors=errors,
            warnings=warnings,
            output="\n".join(outputs),
        )

        level = "info" if passed else "warn"
        state.add_log(
            f"Validation {'passed' if passed else 'failed'}: "
            f"{len(errors)} error(s), {len(warnings)} warning(s)",
            level=level,
        )
        return state

    # ── Check helpers ──────────────────────────────────────────────

    async def _node_check(self) -> tuple[bool, str]:
        js_files = list(self._dir.rglob("*.js")) + list(self._dir.rglob("*.mjs"))
        if not js_files:
            return True, "No JS files to check"
        errors = []
        for f in js_files:
            ok, out = await self._run(["node", "--check", str(f)])
            if not ok:
                errors.append(out)
        return (not errors), "\n".join(errors) if errors else "OK"

    async def _eslint_check(self) -> tuple[bool, str]:
        return await self._run(
            ["eslint", str(self._dir), "--ext", ".js,.ts,.mjs", "--max-warnings", "0"]
        )

    async def _tsc_check(self) -> tuple[bool, str]:
        return await self._run(
            ["tsc", "--noEmit", "--strict", "--allowJs", "--checkJs"],
            cwd=self._dir,
        )

    async def _npm_test(self) -> tuple[bool, str]:
        return await self._run(["npm", "test", "--", "--passWithNoTests"], cwd=self._dir)

    @staticmethod
    async def _run(
        cmd: list[str],
        cwd: Optional[Path] = None,
    ) -> tuple[bool, str]:
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=str(cwd) if cwd else None,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
            stdout, _ = await proc.communicate()
            output = stdout.decode(errors="replace")
            return proc.returncode == 0, output
        except FileNotFoundError as exc:
            return False, str(exc)
