"""
runner/analyzer.py — LLM-based task analysis

Produces: task type, list of requirements, execution plan.
"""

from __future__ import annotations

from typing import Optional

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from core.llm.factory import structured_chain
from core.logging import log_step
from models.state import ExecutionPlan, Requirement, RunState


# ── LLM output schemas ─────────────────────────────────────────────────────

class _AnalysisOutput(BaseModel):
    task_title: str
    task_type: str = Field(description="e.g. 'frontend', 'algorithm', 'fullstack'")
    summary: str
    requirements: list[dict]


class _PlanOutput(BaseModel):
    steps: list[str]
    estimated_complexity: str
    tech_stack: list[str]


# ── Prompts ────────────────────────────────────────────────────────────────

_ANALYSIS_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        "You are an expert software engineer. Analyze the given assignment and return "
        "structured data about it. Be concise and precise.",
    ),
    ("human", "Assignment text:\n\n{task_text}"),
])

_PLAN_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        "You are a senior engineer creating a step-by-step implementation plan. "
        "Return an ordered list of actionable steps.",
    ),
    ("human", "Task: {task_title}\nType: {task_type}\nSummary: {summary}"),
])


# ── Analyzer ───────────────────────────────────────────────────────────────

class TaskAnalyzer:
    """Calls LLM to extract requirements and build an execution plan."""

    def __init__(self) -> None:
        self._analysis_chain = structured_chain(_ANALYSIS_PROMPT, _AnalysisOutput)
        self._plan_chain = structured_chain(_PLAN_PROMPT, _PlanOutput)

    async def analyze(self, state: RunState) -> RunState:
        log_step("analyze", "Analyzing task with LLM")

        analysis: _AnalysisOutput = await self._analysis_chain.ainvoke(
            {"task_text": state.current_task or ""}
        )

        state.task_title = analysis.task_title
        state.task_type = analysis.task_type

        state.extracted_requirements = [
            Requirement(
                title=r.get("title", ""),
                description=r.get("description", ""),
                priority=r.get("priority", "normal"),
            )
            for r in analysis.requirements
        ]

        plan: _PlanOutput = await self._plan_chain.ainvoke(
            {
                "task_title": analysis.task_title,
                "task_type": analysis.task_type,
                "summary": analysis.summary,
            }
        )

        state.execution_plan = ExecutionPlan(
            steps=plan.steps,
            estimated_complexity=plan.estimated_complexity,
            tech_stack=plan.tech_stack,
        )

        state.add_log(
            f"Analysis done: type={analysis.task_type}, "
            f"requirements={len(state.extracted_requirements)}, "
            f"plan_steps={len(plan.steps)}"
        )
        return state
