// Returns: part or all of a line's amount given back.

import { openBook, returnedOnLine } from "./book.ts";
import { conflict, invalid, notFound } from "./errors.ts";
import { asObject, date, id } from "./input.ts";
import { formatAmount, parseAmount } from "./money.ts";
import type { Engine } from "./ports.ts";

export async function addReturn(engine: Engine, raw: unknown) {
  const input = asObject(raw);
  const lineId = id(input, "line");
  const book = await openBook(engine.store);
  const line = book.line(lineId);
  if (!line) throw notFound(`no line ${lineId}`);
  const purchase = book.purchase(line.purchase_id)!;
  const amount = parseAmount(input.amount, purchase.currency);
  if (amount <= 0) throw invalid("a return is more than zero");
  const day = date(input.date, "date");
  if (!book.isLive(purchase)) throw conflict("that purchase is removed or undone");
  if (returnedOnLine(book, lineId) + amount > line.amount) throw conflict("the returns would be more than the line amount");
  const row = { id: engine.ids.next("ret"), line_id: lineId, amount, date: day, created_at: engine.clock.now() };
  await engine.store.insert("returns", row);
  return { id: row.id, line: lineId, amount: formatAmount(amount, purchase.currency), date: day };
}
