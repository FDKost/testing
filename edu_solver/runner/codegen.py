"""
runner/codegen.py — LLM-based code generation + self-fix

Produces: list of GeneratedFile objects written to disk.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from core.llm.factory import structured_chain
from core.logging import log_step, log_info
from env.settings import get_settings
from models.state import GeneratedFile, RunState, ValidationResult


# ── LLM output schemas ─────────────────────────────────────────────────────

class _FileSpec(BaseModel):
    path: str
    content: str
    language: str = "javascript"


class _CodeOutput(BaseModel):
    files: list[_FileSpec]
    explanation: str = ""


class _FixOutput(BaseModel):
    files: list[_FileSpec]
    changes_summary: str = ""


# ── Prompts ────────────────────────────────────────────────────────────────

_CODEGEN_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        "You are an expert JavaScript/TypeScript developer. Generate a complete, "
        "working solution for the given assignment. Include all necessary files.",
    ),
    (
        "human",
        "Task: {task_title}\n"
        "Type: {task_type}\n"
        "Requirements:\n{requirements}\n\n"
        "Plan:\n{plan_steps}",
    ),
])

_FIX_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        "You are a senior developer debugging and fixing code. "
        "Correct all errors listed below and return the fixed files.",
    ),
    (
        "human",
        "Original files:\n{files}\n\n"
        "Validation errors:\n{errors}\n\n"
        "Fix all issues.",
    ),
])


# ── Generator ──────────────────────────────────────────────────────────────

class CodeGenerator:
    """Generates code and self-heals validation failures."""

    def __init__(self, output_dir: Optional[Path] = None) -> None:
        self._output_dir = output_dir or Path("./solution")
        self._gen_chain = structured_chain(_CODEGEN_PROMPT, _CodeOutput, temperature=0.2)
        self._fix_chain = structured_chain(_FIX_PROMPT, _FixOutput, temperature=0.1)

    # ── Generate ───────────────────────────────────────────────────

    async def generate(self, state: RunState) -> RunState:
        log_step("generate", "Generating solution code")

        requirements_text = "\n".join(
            f"- [{r.priority}] {r.title}: {r.description}"
            for r in state.extracted_requirements
        )
        plan_steps_text = "\n".join(
            f"{i + 1}. {s}"
            for i, s in enumerate(state.execution_plan.steps if state.execution_plan else [])
        )

        result: _CodeOutput = await self._gen_chain.ainvoke(
            {
                "task_title": state.task_title or "",
                "task_type": state.task_type or "",
                "requirements": requirements_text,
                "plan_steps": plan_steps_text,
            }
        )

        state.generated_code = [
            GeneratedFile(path=f.path, content=f.content, language=f.language)
            for f in result.files
        ]

        self._write_files(state.generated_code)
        state.add_log(f"Generated {len(state.generated_code)} file(s)")
        return state

    # ── Fix ────────────────────────────────────────────────────────

    async def fix(self, state: RunState) -> RunState:
        cfg = get_settings()
        if state.fix_attempts >= cfg.max_fix_attempts:
            log_info(f"Max fix attempts ({cfg.max_fix_attempts}) reached — skipping")
            return state

        state.fix_attempts += 1
        log_step("fix", f"Self-healing attempt {state.fix_attempts}/{cfg.max_fix_attempts}")

        files_text = "\n\n".join(
            f"### {gf.path}\n```{gf.language}\n{gf.content}\n```"
            for gf in state.generated_code
        )
        errors_text = "\n".join(
            state.validation_results.errors if state.validation_results else []
        )

        result: _FixOutput = await self._fix_chain.ainvoke(
            {"files": files_text, "errors": errors_text}
        )

        state.generated_code = [
            GeneratedFile(path=f.path, content=f.content, language=f.language)
            for f in result.files
        ]

        self._write_files(state.generated_code)
        state.add_log(
            f"Fix attempt {state.fix_attempts}: {result.changes_summary}"
        )
        return state

    # ── I/O ────────────────────────────────────────────────────────

    def _write_files(self, files: list[GeneratedFile]) -> None:
        self._output_dir.mkdir(parents=True, exist_ok=True)
        for gf in files:
            dest = self._output_dir / gf.path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(gf.content, encoding="utf-8")
        log_info(f"Wrote {len(files)} file(s) to {self._output_dir}")
