// Backup: everything stored, as one value that can be written to a file and put back into a new store.

import { conflict, invalid } from "./errors.ts";
import type { Engine } from "./ports.ts";
import { TABLES, type Rows, type TableName } from "../storage/tables.ts";

const FORMAT = "purchase-engine-backup";
const VERSION = 1;

export interface Backup {
  format: typeof FORMAT;
  version: number;
  made_at: string;
  tables: { [T in TableName]: Rows[T][] };
}

export async function makeBackup(engine: Engine): Promise<Backup> {
  const tables: Record<string, unknown[]> = {};
  for (const table of TABLES) tables[table] = await engine.store.all(table);
  return { format: FORMAT, version: VERSION, made_at: engine.clock.now(), tables: tables as Backup["tables"] };
}

function checkBackup(value: unknown): Backup {
  const backup = value as Backup;
  const ok = typeof backup === "object" && backup !== null && backup.format === FORMAT && backup.version === VERSION &&
    typeof backup.tables === "object" && backup.tables !== null &&
    TABLES.every((t) => backup.tables[t] === undefined || Array.isArray(backup.tables[t]));
  if (!ok) throw invalid("that file is not a backup written by this engine");
  return backup;
}

/** Fill a new store from a backup. Nothing is ever written over: the store must hold nothing yet. */
export async function restoreBackup(engine: Engine, value: unknown) {
  const backup = checkBackup(value);
  for (const table of TABLES) {
    if ((await engine.store.all(table)).length > 0) throw conflict("restore is for a new database; this one holds data");
  }
  for (const table of TABLES) {
    for (const row of backup.tables[table] ?? []) await engine.store.insert(table, row as never);
  }
  return { ok: true };
}
