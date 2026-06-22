"""
pipeline/graph.py — LangGraph StateGraph wiring

Defines all nodes, edges (including the self-healing loop),
and the public run_pipeline() entrypoint.
"""

from __future__ import annotations

import re
from pathlib import Path

from langgraph.graph import END, StateGraph

from core.browser.handler import BrowserHandler
from core.logging import log_step
from core.vcs.git_handler import GitHandler
from env.settings import get_settings
from models.state import PipelineStep, RunState, RunStatus, SubmitStatus
from runner.analyzer import TaskAnalyzer
from runner.codegen import CodeGenerator
from runner.submitter import Submitter
from runner.validator import CodeValidator

# ── Shared solution directory ──────────────────────────────────────────────
_SOLUTION_DIR = Path("./solution")


# ── Node functions ─────────────────────────────────────────────────────────

async def node_open_page(state: RunState) -> RunState:
    browser = _get_browser()
    await browser.goto(state.assignment_url)
    await browser.login_if_needed()

    state.current_task = await browser.extract_task_text()
    state.task_title = await browser.get_page_title()
    state.current_step = PipelineStep.analyze
    state.save_checkpoint()
    log_step("open_page", f"Page loaded, {len(state.current_task or '')} chars extracted")
    return state


async def node_analyze(state: RunState) -> RunState:
    analyzer = TaskAnalyzer()
    state = await analyzer.analyze(state)
    state.current_step = PipelineStep.generate
    state.save_checkpoint()
    return state


async def node_generate(state: RunState) -> RunState:
    gen = CodeGenerator(output_dir=_SOLUTION_DIR)
    state = await gen.generate(state)
    state.current_step = PipelineStep.validate
    state.save_checkpoint()
    return state


async def node_validate(state: RunState) -> RunState:
    validator = CodeValidator(solution_dir=_SOLUTION_DIR)
    state = await validator.validate(state)

    cfg = get_settings()
    if state.validation_results and state.validation_results.passed:
        state.current_step = PipelineStep.push
    elif state.fix_attempts < cfg.max_fix_attempts:
        state.current_step = PipelineStep.fix
    else:
        log_step("validate", "Max fix attempts reached — proceeding to push anyway")
        state.current_step = PipelineStep.push

    state.save_checkpoint()
    return state


async def node_fix(state: RunState) -> RunState:
    gen = CodeGenerator(output_dir=_SOLUTION_DIR)
    state = await gen.fix(state)
    state.current_step = PipelineStep.validate  # loop back
    return state


async def node_push(state: RunState) -> RunState:
    git = GitHandler()
    repo_name = _repo_name_from(state.task_title or "solution")
    state.repository_url = await git.prepare_repo(state.generated_code, repo_name)
    state.current_step = PipelineStep.submit
    state.save_checkpoint()
    return state


async def node_submit(state: RunState) -> RunState:
    browser = _get_browser()
    submitter = Submitter(browser)
    state = await submitter.submit(state)
    state.current_step = PipelineStep.done
    state.status = (
        RunStatus.completed
        if state.submission_status == SubmitStatus.submitted
        else RunStatus.failed
    )
    state.save_checkpoint()
    return state


# ── Routing ────────────────────────────────────────────────────────────────

def _route_after_validate(state: RunState) -> str:
    return state.current_step.value  # "fix" | "push"


# ── Graph assembly ─────────────────────────────────────────────────────────

def _build_graph() -> StateGraph:
    g = StateGraph(RunState)

    g.add_node("open_page", node_open_page)
    g.add_node("analyze",   node_analyze)
    g.add_node("generate",  node_generate)
    g.add_node("validate",  node_validate)
    g.add_node("fix",       node_fix)
    g.add_node("push",      node_push)
    g.add_node("submit",    node_submit)

    g.set_entry_point("open_page")
    g.add_edge("open_page", "analyze")
    g.add_edge("analyze",   "generate")
    g.add_edge("generate",  "validate")
    g.add_conditional_edges(
        "validate",
        _route_after_validate,
        {"fix": "fix", "push": "push"},
    )
    g.add_edge("fix",    "validate")   # self-healing loop
    g.add_edge("push",   "submit")
    g.add_edge("submit", END)

    return g


# ── Browser singleton (per-run) ────────────────────────────────────────────

_browser_instance: BrowserHandler | None = None


def _get_browser() -> BrowserHandler:
    global _browser_instance
    if _browser_instance is None:
        _browser_instance = BrowserHandler()
    return _browser_instance


# ── Public API ─────────────────────────────────────────────────────────────

async def run_pipeline(assignment_url: str) -> RunState:
    global _browser_instance
    _browser_instance = BrowserHandler()

    try:
        await _browser_instance.start()

        graph = _build_graph().compile()
        initial = RunState(assignment_url=assignment_url, status=RunStatus.running)
        final: RunState = await graph.ainvoke(initial)
        return final

    finally:
        await _browser_instance.stop()
        _browser_instance = None


# ── Helpers ────────────────────────────────────────────────────────────────

def _repo_name_from(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug[:40] or "solution"
