// Finding purchases by text, date, who they are for and size; and counting what was found.

import { livePurchases, openBook, purchaseTotal, type Book } from "./book.ts";
import { invalid } from "./errors.ts";
import { asObject, date, flag, type Input } from "./input.ts";
import { checkCurrency, formatAmount, parseThousandths, toThousandths } from "./money.ts";
import type { Engine } from "./ports.ts";
import { checkTarget } from "./shares.ts";
import { wholeNumber } from "./input.ts";
import { purchaseView } from "./view.ts";
import type { PurchaseRow } from "../storage/tables.ts";

type Test = (purchase: PurchaseRow) => boolean;

function buildTests(book: Book, input: Input): Test[] {
  const tests: Test[] = [];
  const given = (field: string) => input[field] !== undefined && input[field] !== null;

  if (given("text")) {
    if (typeof input.text !== "string" || input.text === "") throw invalid("text must be a string that is not empty");
    const needle = input.text.toLowerCase();
    tests.push((p) => p.merchant.toLowerCase().includes(needle) ||
      book.linesOf(p.id).some((l) => l.description.toLowerCase().includes(needle)));
  }
  if (given("from")) {
    const from = date(input.from, "from");
    tests.push((p) => p.date >= from);
  }
  if (given("to")) {
    const to = date(input.to, "to");
    tests.push((p) => p.date <= to);
  }
  for (const kind of ["person", "project"] as const) {
    if (!given(kind)) continue;
    const wanted = input[kind];
    if (typeof wanted !== "string") throw invalid(`${kind} must be an id`);
    checkTarget(book, { person: kind === "person" ? wanted : null, project: kind === "project" ? wanted : null });
    const column = kind === "person" ? "person_id" : "project_id";
    tests.push((p) => book.linesOf(p.id).some((l) => book.sharesOf(l.id).some((s) => s[column] === wanted)));
  }
  const unassigned = flag(input, "unassigned");
  if (unassigned !== null) {
    tests.push((p) => book.linesOf(p.id).some((l) => book.sharesOf(l.id).length === 0) === unassigned);
  }
  if (given("min_total")) {
    const min = parseThousandths(input.min_total);
    tests.push((p) => toThousandths(purchaseTotal(book, p.id), p.currency) >= min);
  }
  if (given("max_total")) {
    const max = parseThousandths(input.max_total);
    tests.push((p) => toThousandths(purchaseTotal(book, p.id), p.currency) <= max);
  }
  if (given("currency")) {
    const currency = checkCurrency(input.currency);
    tests.push((p) => p.currency === currency);
  }
  return tests;
}

function find(book: Book, input: Input): PurchaseRow[] {
  const tests = buildTests(book, input);
  return livePurchases(book).filter((p) => tests.every((test) => test(p)));
}

export async function searchPurchases(engine: Engine, raw: unknown) {
  const input = asObject(raw);
  const offset = input.offset === undefined ? 0 : wholeNumber(input.offset, "offset", 0);
  const limit = input.limit === undefined ? Infinity : wholeNumber(input.limit, "limit", 1);
  const book = await openBook(engine.store);
  return find(book, input).slice(offset, offset + limit).map((p) => purchaseView(book, p));
}

export async function countPurchases(engine: Engine, raw: unknown) {
  const book = await openBook(engine.store);
  const found = find(book, asObject(raw));
  const byCurrency = new Map<string, number>();
  for (const p of found) byCurrency.set(p.currency, (byCurrency.get(p.currency) ?? 0) + purchaseTotal(book, p.id));
  return {
    count: found.length,
    totals: [...byCurrency.keys()].sort().map((c) => ({ currency: c, total: formatAmount(byCurrency.get(c)!, c) })),
  };
}
