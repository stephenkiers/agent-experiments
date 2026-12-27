// The record of what the engine decided by itself: what decided it, and why.

import type { Engine } from "./ports.ts";
import type { DecisionRow } from "../storage/tables.ts";

export async function recordDecision(
  engine: Engine, kind: DecisionRow["kind"], subjectId: string, decidedBy: string, reason: string,
): Promise<void> {
  await engine.store.insert("decisions", {
    id: engine.ids.next("dec"), kind, subject_id: subjectId, decided_by: decidedBy, reason,
    created_at: engine.clock.now(),
  });
}
