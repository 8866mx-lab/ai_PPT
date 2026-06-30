"""Task workflow package — unified stage machine."""

from src.workflow.service import TransitionResult, transition_task
from src.workflow.snapshot import TaskSnapshot, build_task_snapshot
from src.workflow.stages import TaskStage, legacy_status_for_stage, parse_stage

__all__ = [
    "TaskStage",
    "TaskSnapshot",
    "TransitionResult",
    "build_task_snapshot",
    "legacy_status_for_stage",
    "parse_stage",
    "transition_task",
]
