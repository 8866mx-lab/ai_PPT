"""Slide regeneration workflow node (single-page edit)."""

from __future__ import annotations

from src.workflow.nodes.base import NodeContext, NodeOutput, RetryPolicy, WorkflowNode
from src.workflow.snapshot import TaskSnapshot
from src.workflow.stages import TaskStage, parse_stage


class SlideRegenNode(WorkflowNode):
    """Single-slide regeneration while in EDITING."""

    stage = TaskStage.PREVIEW_READY
    retry_policy = RetryPolicy(max_attempts=2)
    timeout_seconds = 600.0

    def can_run(self, snapshot: TaskSnapshot) -> bool:
        if snapshot.cancel_requested:
            return False
        return parse_stage(snapshot.current_stage) == TaskStage.EDITING

    async def run(self, ctx: NodeContext) -> NodeOutput:
        from src.services.slide_service import regenerate_slide_for_orchestrator

        index = ctx.slide_index or int(ctx.extra.get("slide_index", 0))
        instruction = ctx.instruction or str(ctx.extra.get("instruction", ""))
        await regenerate_slide_for_orchestrator(
            ctx.task_id,
            index,
            instruction,
            run_id=ctx.run_id,
        )
        return NodeOutput(
            target_stage=TaskStage.PREVIEW_READY,
            transition_kwargs={
                "stage_progress_patch": {"message": f"第 {index} 页已重新生成"},
            },
            public_summary=f"第 {index} 页已更新",
            auto_continue=False,
        )
