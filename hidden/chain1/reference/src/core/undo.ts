// Undo and redo of a purchase, a return or a rule. An undone thing is marked and kept.

import { openBook } from "./book.ts";
import { conflict, invalid, notFound } from "./errors.ts";
import { asObject, optionalText, type Input } from "./input.ts";
import type { Engine } from "./ports.ts";
import type { TableName, UndoRow } from "../storage/tables.ts";

type Kind = UndoRow["kind"];
const TABLE_OF: Record<Kind, TableName> = { purchase: "purchases", return: "returns", rule: "rules" };

async function subject(engine: Engine, input: Input): Promise<{ kind: Kind; id: string }> {
  const kinds = (Object.keys(TABLE_OF) as Kind[]).filter((k) => input[k] !== undefined && input[k] !== null);
  if (kinds.length !== 1) throw invalid("name exactly one purchase, return or rule");
  const kind = kinds[0];
  const id = input[kind];
  if (typeof id !== "string" || id === "") throw invalid(`${kind} must be an id`);
  if (!(await engine.store.get(TABLE_OF[kind], id))) throw notFound(`no ${kind} ${id}`);
  return { kind, id };
}

export async function undo(engine: Engine, raw: unknown) {
  const input = asObject(raw);
  const { kind, id } = await subject(engine, input);
  const why = optionalText(input, "why");
  const book = await openBook(engine.store);
  if (book.isUndone(kind, id)) throw conflict(`that ${kind} is already undone`);
  await engine.store.insert("undos", {
    id: engine.ids.next("und"), kind, subject_id: id, why, undone_at: engine.clock.now(), redone_at: null,
  });
  return { kind, id, undone: true };
}

export async function redo(engine: Engine, raw: unknown) {
  const { kind, id } = await subject(engine, asObject(raw));
  const book = await openBook(engine.store);
  const mark = book.undos.find((u) => u.kind === kind && u.subject_id === id);
  if (!mark) throw conflict(`that ${kind} is not undone`);
  if (kind === "return") await checkReturnStillFits(engine, id);
  await engine.store.update("undos", mark.id, { redone_at: engine.clock.now() });
  return { kind, id, undone: false };
}

/** A return that comes back must still fit under its line amount. */
async function checkReturnStillFits(engine: Engine, returnId: string): Promise<void> {
  const book = await openBook(engine.store);
  const row = (await engine.store.get("returns", returnId))!;
  const line = book.line(row.line_id)!;
  const counted = book.returnsOf(line.id).reduce((a, r) => a + r.amount, 0);
  if (counted + row.amount > line.amount) throw conflict("the returns would be more than the line amount");
}

export async function listUndone(engine: Engine) {
  const book = await openBook(engine.store);
  return book.undos.map((u) => ({ kind: u.kind, id: u.subject_id, why: u.why }));
}
