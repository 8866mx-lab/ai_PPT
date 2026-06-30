"""Agent pipeline workflow node.

DEPRECATED / NOT ON PRODUCTION PATH — ``AgentPipelineNode`` is not registered in
``workflow/nodes/registry.py``. The live pipeline uses granular nodes in
``pipeline_nodes.py`` (ParseBrief → Clarify → Research → Outline → Theme).
"""

from __future__ import annotations

import asyncio

from src.workflow.nodes.base import NodeContext, NodeOutput, RetryPolicy, WorkflowNode
from src.workflow.snapshot import TaskSnapshot
from src.workflow.stages import TaskStage, parse_stage

_AGENT_ACTIVE = frozenset(
    {
        TaskStage.INIT,
        TaskStage.INTENT_PARSED,
        TaskStage.CLARIFYING,
        TaskStage.REQUIREMENT_CONFIRMED,
        TaskStage.RESEARCH_PLANNED,
        TaskStage.RESEARCHING,
        TaskStage.EVIDENCE_READY,
    }
)


class AgentPipelineNode(WorkflowNode):
    """Runs the pre-outline agent pipeline (understanding → outline).

    NOT REGISTERED — see module docstring. Do not wire into registry without review.
    """

    stage = TaskStage.OUTLINE_GENERATED
    retry_policy = RetryPolicy(
        max_attempts=2,
        base_delay_seconds=0.01,
        retryable_exceptions=(TimeoutError, asyncio.TimeoutError),
    )
    timeout_seconds = 900.0

    def can_run(self, snapshot: TaskSnapshot) -> bool:
        stage = parse_stage(snapshot.current_stage)
        if snapshot.cancel_requested:
            return False
        if stage in _AGENT_ACTIVE:
            return True
        if stage == TaskStage.FAILED_RETRYABLE:
            return True
        if stage == TaskStage.OUTLINE_GENERATED:
            sp = snapshot.stage_progress or {}
            return not sp.get("awaiting_outline_confirm")
        return False

    async def run(self, ctx: NodeContext) -> NodeOutput:
        from src.services.agent_service import run_agent_pipeline_for_orchestrator

        result = await run_agent_pipeline_for_orchestrator(
            ctx.task_id,
            ctx.user_message,
            run_id=ctx.run_id,
        )
        return NodeOutput(
            target_stage=TaskStage.OUTLINE_GENERATED,
            progress=result.get("progress", 0.55),
            stage_progress_patch={"awaiting_outline_confirm": True},
            transition_kwargs={
                "stage_progress_patch": {
                    "message": "大纲已生成，请确认后继续",
                    "awaiting_outline_confirm": True,
                },
                "progress": result.get("progress", 0.55),
            },
            public_summary=f"已生成 {result.get('page_count', 0)} 页大纲",
            checkpoint_refs={"page_count": result.get("page_count", 0)},
            auto_continue=False,
        )
