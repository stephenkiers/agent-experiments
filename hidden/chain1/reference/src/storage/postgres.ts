// Storage on Postgres. All SQL of the engine is in this folder.

import pg from "pg";
import type { Storage } from "./storage.ts";
import { COLUMNS, type Rows, type TableName } from "./tables.ts";
import { runMigrations } from "./migrate.ts";

const BIGINT_OID = 20;

function columnsOf(table: TableName): readonly string[] {
  const columns = COLUMNS[table];
  if (!columns) throw new Error(`no such table: ${table}`);
  return columns;
}

export class PostgresStorage implements Storage {
  private client: pg.Client;
  private connected = false;

  constructor(connectionString: string) {
    const types = { getTypeParser: (oid: number, format?: string) =>
      oid === BIGINT_OID ? (v: string) => Number(v) : pg.types.getTypeParser(oid, format as "text") };
    this.client = new pg.Client({ connectionString, types: types as pg.CustomTypesConfig });
  }

  private async db(): Promise<pg.Client> {
    if (!this.connected) {
      await this.client.connect();
      this.connected = true;
    }
    return this.client;
  }

  async prepare(): Promise<void> {
    await runMigrations(await this.db());
  }

  async insert<T extends TableName>(table: T, row: Rows[T]): Promise<void> {
    const columns = columnsOf(table);
    const values = columns.map((c) => (row as unknown as Record<string, unknown>)[c] ?? null);
    const marks = columns.map((_, i) => `$${i + 1}`).join(", ");
    await (await this.db()).query(`INSERT INTO ${table} (${columns.join(", ")}) VALUES (${marks})`, values);
  }

  async update<T extends TableName>(table: T, id: string, changes: Partial<Rows[T]>): Promise<void> {
    const columns = columnsOf(table).filter((c) => c !== "id" && c in changes);
    if (columns.length === 0) return;
    const sets = columns.map((c, i) => `${c} = $${i + 2}`).join(", ");
    const values = columns.map((c) => (changes as Record<string, unknown>)[c] ?? null);
    await (await this.db()).query(`UPDATE ${table} SET ${sets} WHERE id = $1`, [id, ...values]);
  }

  async get<T extends TableName>(table: T, id: string): Promise<Rows[T] | null> {
    const columns = columnsOf(table).join(", ");
    const result = await (await this.db()).query(`SELECT ${columns} FROM ${table} WHERE id = $1`, [id]);
    return (result.rows[0] as Rows[T] | undefined) ?? null;
  }

  async all<T extends TableName>(table: T): Promise<Rows[T][]> {
    const columns = columnsOf(table).join(", ");
    const result = await (await this.db()).query(`SELECT ${columns} FROM ${table} ORDER BY seq`);
    return result.rows as Rows[T][];
  }

  async begin(): Promise<void> {
    await (await this.db()).query("BEGIN");
  }

  async commit(): Promise<void> {
    await (await this.db()).query("COMMIT");
  }

  async rollback(): Promise<void> {
    await (await this.db()).query("ROLLBACK");
  }

  async close(): Promise<void> {
    if (this.connected) await this.client.end();
    this.connected = false;
  }
}
