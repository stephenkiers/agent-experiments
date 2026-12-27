// Writing the shares of a line. Shares are never deleted: the old ones are marked as replaced.

import type { Book } from "./book.ts";
import { notFound } from "./errors.ts";
import type { Engine } from "./ports.ts";

export interface NewShare {
  person: string | null;
  project: string | null;
  amount: number;
}

export interface Decider {
  by: "hand" | "rule";
  rule: string | null;
}

export const BY_HAND: Decider = { by: "hand", rule: null };

export function checkTarget(book: Book, target: { person: string | null; project: string | null }): void {
  if (target.person !== null && !book.people.some((p) => p.id === target.person)) throw notFound(`no person ${target.person}`);
  if (target.project !== null && !book.projects.some((p) => p.id === target.project)) throw notFound(`no project ${target.project}`);
}

export async function insertShares(engine: Engine, lineId: string, shares: NewShare[], decider: Decider): Promise<void> {
  const now = engine.clock.now();
  for (const [position, share] of shares.entries()) {
    await engine.store.insert("shares", {
      id: engine.ids.next("shr"), line_id: lineId, position, person_id: share.person, project_id: share.project,
      amount: share.amount, decided_by: decider.by, rule_id: decider.rule, replaced_at: null, replaced_why: null,
      created_at: now,
    });
  }
}

/** Put new shares in place of the ones the line has now. An empty list makes the line for nobody. */
export async function replaceShares(
  engine: Engine, book: Book, lineId: string, shares: NewShare[], decider: Decider, why: string,
): Promise<void> {
  const now = engine.clock.now();
  for (const old of book.sharesOf(lineId)) {
    await engine.store.update("shares", old.id, { replaced_at: now, replaced_why: why });
  }
  await insertShares(engine, lineId, shares, decider);
}
