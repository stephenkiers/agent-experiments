// Saying by hand who a line is for: wholly (assign) or shared out (split).

import { openBook } from "./book.ts";
import { recordDecision } from "./decisions.ts";
import { invalid, notFound } from "./errors.ts";
import { asObject, id, target, wholeNumber } from "./input.ts";
import { allocate, parseAmount } from "./money.ts";
import type { Engine } from "./ports.ts";
import { BY_HAND, checkTarget, replaceShares, type NewShare } from "./shares.ts";
import { lineView } from "./view.ts";

async function showLine(engine: Engine, lineId: string) {
  const book = await openBook(engine.store);
  const line = book.line(lineId);
  if (!line) throw notFound(`no line ${lineId}`);
  return lineView(book, line);
}

export async function assignLine(engine: Engine, raw: unknown) {
  const input = asObject(raw);
  const lineId = id(input, "line");
  const who = target(input, true);
  const book = await openBook(engine.store);
  const line = book.line(lineId);
  if (!line) throw notFound(`no line ${lineId}`);
  checkTarget(book, who);
  const shares = who.person === null && who.project === null ? [] : [{ ...who, amount: line.amount }];
  await replaceShares(engine, book, lineId, shares, BY_HAND, "assigned by hand");
  return showLine(engine, lineId);
}

const WAYS = ["share", "percent", "quantity", "amount"] as const;
type Way = (typeof WAYS)[number];

export async function splitLine(engine: Engine, raw: unknown) {
  const input = asObject(raw);
  const lineId = id(input, "line");
  const way = input.by as Way;
  if (!WAYS.includes(way)) throw invalid(`by must be one of ${WAYS.join(", ")}`);
  if (!Array.isArray(input.parts) || input.parts.length === 0) throw invalid("parts must hold at least one part");
  const book = await openBook(engine.store);
  const line = book.line(lineId);
  if (!line) throw notFound(`no line ${lineId}`);
  const currency = book.purchase(line.purchase_id)!.currency;

  const parts = input.parts.map((p) => asObject(p));
  const targets = parts.map((p) => target(p));
  const names = targets.map((t) => (t.person !== null ? `person:${t.person}` : `project:${t.project}`));
  if (new Set(names).size !== names.length) throw invalid("nobody is named twice in a split");

  let amounts: number[];
  let leftover = 0;
  if (way === "amount") {
    amounts = parts.map((p) => parseAmount(p.value, currency));
    if (amounts.reduce((a, b) => a + b, 0) !== line.amount) throw invalid("the amounts must add up to the line amount");
  } else {
    const values = parts.map((p) => wholeNumber(p.value, "value", 1));
    const whole = values.reduce((a, b) => a + b, 0);
    if (way === "percent" && whole !== 100) throw invalid("the percents must add up to 100");
    if (way === "quantity" && whole !== line.quantity) throw invalid("the quantities must add up to the line's quantity");
    ({ parts: amounts, leftover } = allocate(line.amount, values));
  }
  for (const t of targets) checkTarget(book, t);

  const shares: NewShare[] = targets.map((t, i) => ({ ...t, amount: amounts[i] }));
  await replaceShares(engine, book, lineId, shares, BY_HAND, `split by ${way}`);
  if (leftover > 0) {
    await recordDecision(engine, "leftover_unit", lineId, "division-rule",
      `${leftover} leftover unit(s) went one each to the first ${leftover} part(s) in the order given`);
  }
  return showLine(engine, lineId);
}
