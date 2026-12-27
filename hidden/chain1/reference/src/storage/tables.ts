// The stored records, one type per table, and the column list of each table.
// Amounts are whole smallest units of the purchase's currency. Times are ISO-8601 strings.
// A record that is removed, undone or replaced is marked, never deleted.

export interface PersonRow { id: string; name: string; created_at: string }
export interface ProjectRow { id: string; name: string; created_at: string }

export interface PurchaseRow {
  id: string; merchant: string; date: string; currency: string;
  reader: string | null;
  duplicate_of: string | null;
  removed_at: string | null; removed_why: string | null;
  created_at: string;
}

export interface LineRow {
  id: string; purchase_id: string; position: number;
  description: string; quantity: number; amount: number; note: string | null;
}

export interface ShareRow {
  id: string; line_id: string; position: number;
  person_id: string | null; project_id: string | null; amount: number;
  decided_by: "hand" | "rule"; rule_id: string | null;
  replaced_at: string | null; replaced_why: string | null;
  created_at: string;
}

export interface ReturnRow { id: string; line_id: string; amount: number; date: string; created_at: string }

export interface RuleRow {
  id: string; match: string; person_id: string | null; project_id: string | null; created_at: string;
}

export interface GiftRow {
  id: string; line_id: string; to_person_id: string; occasion: string | null;
  removed_at: string | null; removed_why: string | null; created_at: string;
}

/** One row each time a thing is undone. `redone_at` is set when it is brought back. */
export interface UndoRow {
  id: string; kind: "purchase" | "return" | "rule"; subject_id: string;
  why: string | null; undone_at: string; redone_at: string | null;
}

export interface ReceiptRow {
  id: string; file: string; reader: string; text: string;
  status: "waiting" | "read" | "failed"; purchase_id: string | null;
  created_at: string; settled_at: string | null;
}

/** One row for each thing the engine decided by itself, with what decided it and why. */
export interface DecisionRow {
  id: string; kind: "rule_assignment" | "duplicate_flag" | "leftover_unit" | "duplicate_resolved";
  subject_id: string; decided_by: string; reason: string; created_at: string;
}

export interface Rows {
  people: PersonRow; projects: ProjectRow; purchases: PurchaseRow; lines: LineRow; shares: ShareRow;
  returns: ReturnRow; rules: RuleRow; gifts: GiftRow; undos: UndoRow; receipts: ReceiptRow;
  decisions: DecisionRow;
}

export type TableName = keyof Rows;

export const COLUMNS: { [T in TableName]: readonly (keyof Rows[T] & string)[] } = {
  people: ["id", "name", "created_at"],
  projects: ["id", "name", "created_at"],
  rules: ["id", "match", "person_id", "project_id", "created_at"],
  purchases: ["id", "merchant", "date", "currency", "reader", "duplicate_of", "removed_at", "removed_why", "created_at"],
  lines: ["id", "purchase_id", "position", "description", "quantity", "amount", "note"],
  shares: ["id", "line_id", "position", "person_id", "project_id", "amount", "decided_by", "rule_id",
    "replaced_at", "replaced_why", "created_at"],
  returns: ["id", "line_id", "amount", "date", "created_at"],
  gifts: ["id", "line_id", "to_person_id", "occasion", "removed_at", "removed_why", "created_at"],
  undos: ["id", "kind", "subject_id", "why", "undone_at", "redone_at"],
  receipts: ["id", "file", "reader", "text", "status", "purchase_id", "created_at", "settled_at"],
  decisions: ["id", "kind", "subject_id", "decided_by", "reason", "created_at"],
};

/** Every table, in an order in which rows can be put back (a row comes after the rows it points at). */
export const TABLES = Object.keys(COLUMNS) as TableName[];
