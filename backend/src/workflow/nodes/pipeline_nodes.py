"""ParseBriefNode and ClarifyNode have been merged into coordinator_node.

This file is kept as a shim so any stale imports don't crash at startup.
Do not add new node classes here — all coordinator-stage logic lives in
``src.workflow.graph.nodes.coordinator_node``.
"""
