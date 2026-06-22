"""
models/state.py — Pipeline execution state (Pydantic v2)

Holds all intermediate and final data produced during a single run.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


# ── Enums ──────────────────────────────────────────────────────────────────

class PipelineStep(str, Enum):
    open_page  = "open_page"
    analyze    = "analyze"
    generate   = "generate"
    validate   = "validate"
    fix        = "fix"
    push       = "push"
    submit     = "submit"
    done       = "done"


class RunStatus(str, Enum):
    pending    = "pending"
    running    = "running"
    completed  = "completed"
    failed     = "failed"


class SubmitStatus(str, Enum):
    not_submitted  = "not_submitted"
    submitted      = "submitted"
    submit_failed  = "submit_failed"


# ── Sub-models ─────────────────────────────────────────────────────────────

class Requirement(BaseModel):
    title: str
    description: str
    priority: str = "normal"


class ExecutionPlan(BaseModel):
    steps: list[str]
    estimated_complexity: str = "medium"
    tech_stack: list[str] = Field(default_factory=list)


class GeneratedFile(BaseModel):
    path: str
    content: str
    language: str = "javascript"


class ValidationResult(BaseModel):
    passed: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    output: str = ""


class LogEntry(BaseModel):
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    level: str = "info"
    step: str = ""
    message: str
    data: Optional[Any] = None


class Checkpoint(BaseModel):
    step: PipelineStep
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    state_snapshot: dict[str, Any] = Field(default_factory=dict)


# ── Main state ─────────────────────────────────────────────────────────────

class RunState(BaseModel):
    """Complete mutable state passed through every pipeline node."""

    # Input
    assignment_url: str

    # Progress tracking
    current_step: PipelineStep = PipelineStep.open_page
    status: RunStatus = RunStatus.pending

    # Task data
    task_title: Optional[str] = None
    task_type: Optional[str] = None
    current_task: Optional[str] = None

    # Analysis
    extracted_requirements: list[Requirement] = Field(default_factory=list)
    execution_plan: Optional[ExecutionPlan] = None

    # Code generation
    generated_code: list[GeneratedFile] = Field(default_factory=list)

    # Validation
    validation_results: Optional[ValidationResult] = None

    # VCS / submission
    repository_url: Optional[str] = None
    submission_status: SubmitStatus = SubmitStatus.not_submitted

    # Error handling
    retries_count: int = 0
    fix_attempts: int = 0
    last_error: Optional[str] = None

    # Observability
    logs: list[LogEntry] = Field(default_factory=list)
    checkpoints: list[Checkpoint] = Field(default_factory=list)

    # ── Helpers ────────────────────────────────────────────────────

    @property
    def is_complete(self) -> bool:
        return self.status == RunStatus.completed

    def add_log(self, message: str, level: str = "info", data: Any = None) -> None:
        self.logs.append(
            LogEntry(level=level, step=self.current_step.value, message=message, data=data)
        )

    def save_checkpoint(self) -> None:
        self.checkpoints.append(
            Checkpoint(
                step=self.current_step,
                state_snapshot=self.dict(
                    exclude={"logs", "checkpoints", "generated_code"}
                ),
            )
        )
