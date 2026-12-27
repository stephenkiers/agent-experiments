// Stand-ins for the outside things, for tests: memory storage, a fixed clock, counting ids, and readers.

import type { Engine, ReceiptReader } from "../src/core/ports.ts";
import { columnsReader } from "../src/readers/columns.ts";
import { withOutage } from "../src/readers/outage.ts";
import { plainReader } from "../src/readers/plain.ts";
import { MemoryStorage } from "../src/storage/memory.ts";

export interface TestEngine extends Engine {
  /** Names of readers that are down; change it during a test. */
  down: Set<string>;
}

export function testEngine(): TestEngine {
  let tick = 0;
  let count = 0;
  const down = new Set<string>();
  const readers: ReceiptReader[] = [plainReader, columnsReader].map((r) => withOutage(r, () => down.has(r.name)));
  return {
    store: new MemoryStorage(),
    clock: { now: () => new Date(Date.UTC(2026, 0, 1, 0, 0, tick++)).toISOString() },
    ids: { next: (kind) => `${kind}_${++count}` },
    readers,
    down,
  };
}

export const usd = (lines: object[], more: object = {}) =>
  ({ merchant: "Corner Market", date: "2026-03-14", currency: "USD", lines, ...more });
