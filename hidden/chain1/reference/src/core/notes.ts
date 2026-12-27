// A note on a line.

import { openBook } from "./book.ts";
import { notFound } from "./errors.ts";
import { asObject, id, text } from "./input.ts";
import type { Engine } from "./ports.ts";
import { lineView } from "./view.ts";

export async function noteLine(engine: Engine, raw: unknown) {
  const input = asObject(raw);
  const lineId = id(input, "line");
  const note = input.note === null ? null : text(input, "note");
  if (!(await engine.store.get("lines", lineId))) throw notFound(`no line ${lineId}`);
  await engine.store.update("lines", lineId, { note });
  const book = await openBook(engine.store);
  return lineView(book, book.line(lineId)!);
}
