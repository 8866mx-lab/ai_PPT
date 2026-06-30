"""Workflow node registry.

ParseBriefNode and ClarifyNode have been merged into coordinator_node (LangGraph).
Only SlideRegenNode remains here — it handles single-page regen while in EDITING stage.
C→P→E→V graph segments are driven by ``workflow_service``.
"""

from __future__ import annotations

from src.workflow.nodes.base import WorkflowNode
from src.workflow.nodes.slides import SlideRegenNode

_ALL_NODES: list[WorkflowNode] | None = None


def all_nodes() -> list[WorkflowNode]:
    global _ALL_NODES
    if _ALL_NODES is None:
        _ALL_NODES = [SlideRegenNode()]
    return _ALL_NODES


def find_runnable_node(snapshot) -> WorkflowNode | None:
    for node in all_nodes():
        if node.can_run(snapshot):
            return node
    return None
