"""
tests/test_state.py — Unit tests for RunState
"""

from __future__ import annotations

import pytest

from models.state import (
    ExecutionPlan,
    GeneratedFile,
    LogEntry,
    PipelineStep,
    Requirement,
    RunState,
    RunStatus,
    SubmitStatus,
    ValidationResult,
)


# ── Fixtures ───────────────────────────────────────────────────────────────

@pytest.fixture
def base_state() -> RunState:
    return RunState(assignment_url="https://example.com/task/1")


@pytest.fixture
def full_state() -> RunState:
    state = RunState(assignment_url="https://example.com/task/42")
    state.task_title = "Build a TODO API"
    state.task_type = "backend"
    state.current_task = "Create a REST API for managing TODO items."
    state.extracted_requirements = [
        Requirement(title="CRUD endpoints", description="GET/POST/PUT/DELETE /todos"),
        Requirement(title="Validation", description="Input must be validated", priority="high"),
    ]
    state.execution_plan = ExecutionPlan(
        steps=["Init project", "Write models", "Write routes", "Write tests"],
        estimated_complexity="medium",
        tech_stack=["node", "express", "jest"],
    )
    state.generated_code = [
        GeneratedFile(path="index.js", content='console.log("hello")', language="javascript"),
    ]
    state.validation_results = ValidationResult(passed=True, output="All checks passed")
    state.repository_url = "https://github.com/user/todo-api"
    state.submission_status = SubmitStatus.submitted
    state.status = RunStatus.completed
    return full_state


# ── Basic construction ─────────────────────────────────────────────────────

class TestRunStateDefaults:
    def test_default_step(self, base_state: RunState) -> None:
        assert base_state.current_step == PipelineStep.open_page

    def test_default_status(self, base_state: RunState) -> None:
        assert base_state.status == RunStatus.pending

    def test_default_submission(self, base_state: RunState) -> None:
        assert base_state.submission_status == SubmitStatus.not_submitted

    def test_empty_logs(self, base_state: RunState) -> None:
        assert base_state.logs == []

    def test_empty_checkpoints(self, base_state: RunState) -> None:
        assert base_state.checkpoints == []

    def test_is_complete_false_by_default(self, base_state: RunState) -> None:
        assert not base_state.is_complete


# ── Logging helpers ────────────────────────────────────────────────────────

class TestAddLog:
    def test_adds_entry(self, base_state: RunState) -> None:
        base_state.add_log("test message")
        assert len(base_state.logs) == 1

    def test_log_message(self, base_state: RunState) -> None:
        base_state.add_log("hello world")
        assert base_state.logs[0].message == "hello world"

    def test_log_default_level(self, base_state: RunState) -> None:
        base_state.add_log("msg")
        assert base_state.logs[0].level == "info"

    def test_log_custom_level(self, base_state: RunState) -> None:
        base_state.add_log("error msg", level="error")
        assert base_state.logs[0].level == "error"

    def test_log_carries_step(self, base_state: RunState) -> None:
        base_state.current_step = PipelineStep.generate
        base_state.add_log("generating")
        assert base_state.logs[0].step == "generate"

    def test_multiple_logs(self, base_state: RunState) -> None:
        for i in range(5):
            base_state.add_log(f"msg {i}")
        assert len(base_state.logs) == 5


# ── Checkpointing ──────────────────────────────────────────────────────────

class TestCheckpoints:
    def test_saves_checkpoint(self, base_state: RunState) -> None:
        base_state.save_checkpoint()
        assert len(base_state.checkpoints) == 1

    def test_checkpoint_step(self, base_state: RunState) -> None:
        base_state.current_step = PipelineStep.validate
        base_state.save_checkpoint()
        assert base_state.checkpoints[0].step == PipelineStep.validate

    def test_multiple_checkpoints(self, base_state: RunState) -> None:
        for step in [PipelineStep.analyze, PipelineStep.generate, PipelineStep.validate]:
            base_state.current_step = step
            base_state.save_checkpoint()
        assert len(base_state.checkpoints) == 3


# ── Completion flag ────────────────────────────────────────────────────────

class TestCompletion:
    def test_not_complete_when_pending(self, base_state: RunState) -> None:
        assert not base_state.is_complete

    def test_not_complete_when_running(self, base_state: RunState) -> None:
        base_state.status = RunStatus.running
        assert not base_state.is_complete

    def test_not_complete_when_failed(self, base_state: RunState) -> None:
        base_state.status = RunStatus.failed
        assert not base_state.is_complete

    def test_complete_when_completed(self, base_state: RunState) -> None:
        base_state.status = RunStatus.completed
        assert base_state.is_complete


# ── Sub-model validation ───────────────────────────────────────────────────

class TestSubModels:
    def test_requirement_default_priority(self) -> None:
        r = Requirement(title="foo", description="bar")
        assert r.priority == "normal"

    def test_generated_file_default_language(self) -> None:
        gf = GeneratedFile(path="index.js", content='console.log("ok")')
        assert gf.language == "javascript"

    def test_validation_result_failed_has_errors(self) -> None:
        vr = ValidationResult(passed=False, errors=["SyntaxError line 5"])
        assert not vr.passed
        assert len(vr.errors) == 1

    def test_execution_plan_tech_stack_default(self) -> None:
        plan = ExecutionPlan(steps=["step1"], estimated_complexity="low")
        assert plan.tech_stack == []
