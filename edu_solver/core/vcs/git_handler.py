"""
core/vcs/git_handler.py — Git + GitHub API operations

Handles: init, commit, create remote repo, push.
"""

from __future__ import annotations

import asyncio
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

import httpx

from env.settings import get_settings
from core.logging import log_step, log_info, log_error
from models.state import GeneratedFile


class GitHandler:
    """Manages a temporary local git repo and its GitHub remote."""

    def __init__(self) -> None:
        self._workdir: Optional[Path] = None
        self._repo_name: Optional[str] = None

    # ── Setup ──────────────────────────────────────────────────────

    async def prepare_repo(
        self,
        files: list[GeneratedFile],
        repo_name: str,
    ) -> str:
        """Write files, init git, create GitHub repo, push. Returns clone URL."""
        cfg = get_settings()
        self._repo_name = repo_name

        with tempfile.TemporaryDirectory() as tmpdir:
            workdir = Path(tmpdir)

            # Write generated files
            for gf in files:
                fpath = workdir / gf.path
                fpath.parent.mkdir(parents=True, exist_ok=True)
                fpath.write_text(gf.content, encoding="utf-8")
            log_info(f"Wrote {len(files)} file(s) to temp dir")

            # Git init + config
            await self._run(["git", "init"], workdir)
            await self._run(["git", "config", "user.email", cfg.github_email], workdir)
            await self._run(["git", "config", "user.name", cfg.github_username], workdir)
            await self._run(["git", "add", "."], workdir)
            await self._run(["git", "commit", "-m", "feat: initial solution"], workdir)

            # Create remote repo via API
            clone_url = await self._create_github_repo(repo_name)

            # Push
            remote_url = (
                f"https://{cfg.github_token}@github.com/"
                f"{cfg.github_username}/{repo_name}.git"
            )
            await self._run(["git", "remote", "add", "origin", remote_url], workdir)
            await self._run(["git", "branch", "-M", "main"], workdir)
            await self._run(["git", "push", "-u", "origin", "main"], workdir)
            log_step("push", f"Pushed to {clone_url}")

        return clone_url

    # ── GitHub API ─────────────────────────────────────────────────

    async def _create_github_repo(self, name: str) -> str:
        cfg = get_settings()
        headers = {
            "Authorization": f"token {cfg.github_token}",
            "Accept": "application/vnd.github.v3+json",
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://api.github.com/user/repos",
                headers=headers,
                json={"name": name, "private": False, "auto_init": False},
            )
            resp.raise_for_status()
            clone_url: str = resp.json()["clone_url"]
            log_info(f"GitHub repo created: {clone_url}")
            return clone_url

    # ── Shell helper ───────────────────────────────────────────────

    @staticmethod
    async def _run(cmd: list[str], cwd: Path) -> str:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=str(cwd),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(
                f"Command {' '.join(cmd)} failed:\n{stderr.decode()}"
            )
        return stdout.decode()
