// The in-memory stand-in for storage, used by tests.

import type { Storage } from "./storage.ts";
import { TABLES, type Rows, type TableName } from "./tables.ts";

type Data = { [T in TableName]: Rows[T][] };

function empty(): Data {
  return Object.fromEntries(TABLES.map((t) => [t, []])) as unknown as Data;
}

export class MemoryStorage implements Storage {
  private data: Data = empty();
  private saved: Data | null = null;

  async prepare(): Promise<void> {}

  async insert<T extends TableName>(table: T, row: Rows[T]): Promise<void> {
    if (this.data[table].some((r) => r.id === row.id)) throw new Error(`${table} already has ${row.id}`);
    this.data[table].push({ ...row });
  }

  async update<T extends TableName>(table: T, id: string, changes: Partial<Rows[T]>): Promise<void> {
    const row = this.data[table].find((r) => r.id === id);
    if (!row) throw new Error(`${table} has no ${id}`);
    Object.assign(row, changes);
  }

  async get<T extends TableName>(table: T, id: string): Promise<Rows[T] | null> {
    const row = this.data[table].find((r) => r.id === id);
    return row ? { ...row } : null;
  }

  async all<T extends TableName>(table: T): Promise<Rows[T][]> {
    return this.data[table].map((r) => ({ ...r }));
  }

  async begin(): Promise<void> {
    this.saved = structuredClone(this.data);
  }

  async commit(): Promise<void> {
    this.saved = null;
  }

  async rollback(): Promise<void> {
    if (this.saved) this.data = this.saved;
    this.saved = null;
  }

  async close(): Promise<void> {}
}
