// The one interface through which stored data is read and written. The logic knows only this.
// Two things implement it: Postgres (postgres.ts) and an in-memory stand-in (memory.ts).

import type { Rows, TableName } from "./tables.ts";

export interface Storage {
  /** Make the store ready: bring the schema up to date. Safe to run again. */
  prepare(): Promise<void>;

  insert<T extends TableName>(table: T, row: Rows[T]): Promise<void>;
  /** Change fields of one row. There is no delete: a row is marked instead. */
  update<T extends TableName>(table: T, id: string, changes: Partial<Rows[T]>): Promise<void>;
  get<T extends TableName>(table: T, id: string): Promise<Rows[T] | null>;
  /** All rows of a table in the order they were inserted. */
  all<T extends TableName>(table: T): Promise<Rows[T][]>;

  /** Changes between begin and commit are kept together; rollback drops them. */
  begin(): Promise<void>;
  commit(): Promise<void>;
  rollback(): Promise<void>;
  close(): Promise<void>;
}
