"""Workflow node interface and shared types."""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import Any

from src.workflow.snapshot import ArtifactRef, TaskSnapshot
from src.workflow.stages import TaskStage


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    base_delay_seconds: float = 1.0
    max_delay_seconds: float = 30.0
    retryable_exceptions: tuple[type[BaseException], ...] = (TimeoutError,)


@dataclass
class NodeContext:
    task_id: str
    run_id: str
    snapshot: TaskSnapshot
    user_message: str = ""
    slide_index: int | None = None
    instruction: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class NodeOutput:
    """Structured node result — artifact refs, never raw model text."""

    target_stage: TaskStage
    artifacts: list[ArtifactRef] = field(default_factory=list)
    artifact_payloads: list[tuple[str, int | None, dict[str, Any]]] = field(
        default_factory=list
    )
    progress: float | None = None
    stage_progress_patch: dict[str, Any] = field(default_factory=dict)
    transition_kwargs: dict[str, Any] = field(default_factory=dict)
    public_summary: str = ""
    checkpoint_refs: dict[str, Any] = field(default_factory=dict)
    auto_continue: bool = True


class WorkflowNode(abc.ABC):
    """Base class for orchestrator nodes."""

    stage: TaskStage
    retry_policy: RetryPolicy = RetryPolicy()
    timeout_seconds: float = 600.0

    @abc.abstractmethod
    def can_run(self, snapshot: TaskSnapshot) -> bool:
        """Return True when this node should execute for *snapshot*."""

    @abc.abstractmethod
    async def run(self, ctx: NodeContext) -> NodeOutput:
        """Execute node work; return structured output."""

    def validate_output(self, output: NodeOutput) -> None:
        if output.target_stage is None:
            raise ValueError("NodeOutput.target_stage is required")

    async def persist_output(
        self,
        session: Any,
        ctx: NodeContext,
        output: NodeOutput,
    ) -> None:
        """Default: artifacts recorded via transition_task record_artifact."""

    async def on_cancel(self, ctx: NodeContext) -> None:
        return None
