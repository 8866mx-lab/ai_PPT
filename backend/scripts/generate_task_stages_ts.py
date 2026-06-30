#!/usr/bin/env python3
"""Generate frontend TypeScript types from shared/task_stages.json."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "shared" / "task_stages.json"
OUT = ROOT / "frontend" / "src" / "types" / "taskStages.generated.ts"

TEMPLATE = """/**
 * AUTO-GENERATED from shared/task_stages.json — do not edit manually.
 * Run: python scripts/generate_task_stages_ts.py
 */

export const WORKFLOW_STAGES = {workflow!r} as const
export const CONTROL_STAGES = {control!r} as const
export const TASK_STAGES = [...WORKFLOW_STAGES, ...CONTROL_STAGES] as const

export type TaskStage = (typeof TASK_STAGES)[number]

/** @deprecated Use TaskStage — kept for API backward compatibility */
export type TaskStatus = {legacy_union}

export const LEGACY_STATUS_TO_STAGE: Record<TaskStatus, TaskStage> = {legacy_to_stage!r} as const

export const STAGE_TO_LEGACY_STATUS: Record<TaskStage, TaskStatus> = {stage_to_legacy!r} as const

export function parseTaskStage(value: string): TaskStage {{
  if ((LEGACY_STATUS_TO_STAGE as Record<string, TaskStage>)[value]) {{
    return (LEGACY_STATUS_TO_STAGE as Record<string, TaskStage>)[value]
  }}
  if ((TASK_STAGES as readonly string[]).includes(value)) {{
    return value as TaskStage
  }}
  return 'INIT'
}}

export function legacyStatusForStage(stage: TaskStage): TaskStatus {{
  return STAGE_TO_LEGACY_STATUS[stage] ?? 'created'
}}
"""


def main() -> None:
    data = json.loads(CONFIG.read_text(encoding="utf-8"))
    legacy_keys = sorted(data["legacyStatusMap"].keys())
    legacy_union = " | ".join(f"'{k}'" for k in legacy_keys)

    content = TEMPLATE.format(
        workflow=data["workflowStages"],
        control=data["controlStages"],
        legacy_union=legacy_union,
        legacy_to_stage=data["legacyStatusMap"],
        stage_to_legacy=data["legacyStatusFromStage"],
    )
    OUT.write_text(content, encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
