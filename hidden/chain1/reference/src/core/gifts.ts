// Gifts: a line can be marked as a gift to a person, apart from who the line is for.

import { lineNet, livePurchases, openBook, sum, type Book } from "./book.ts";
import { conflict, notFound } from "./errors.ts";
import { asObject, id, optionalText, wholeNumber } from "./input.ts";
import { checkCurrency, formatAmount } from "./money.ts";
import type { Engine } from "./ports.ts";
import { lineView } from "./view.ts";

export interface GiftEntry {
  to: string;
  purchase: string;
  line: string;
  date: string;
  description: string;
  amount: number;
  occasion: string | null;
}

/** Every gift on a live purchase in one currency, oldest date first, then in the order the lines were added. */
export function giftsIn(book: Book, currency: string): GiftEntry[] {
  const entries: GiftEntry[] = [];
  for (const purchase of livePurchases(book)) {
    if (purchase.currency !== currency) continue;
    for (const line of book.linesOf(purchase.id)) {
      const gift = book.giftOf(line.id);
      if (!gift) continue;
      entries.push({
        to: gift.to_person_id, purchase: purchase.id, line: line.id, date: purchase.date,
        description: line.description, amount: lineNet(book, line), occasion: gift.occasion,
      });
    }
  }
  return entries;
}

async function showLine(engine: Engine, lineId: string) {
  const book = await openBook(engine.store);
  return lineView(book, book.line(lineId)!);
}

async function unmark(engine: Engine, book: Book, lineId: string, why: string): Promise<boolean> {
  const old = book.giftOf(lineId);
  if (old) await engine.store.update("gifts", old.id, { removed_at: engine.clock.now(), removed_why: why });
  return old !== undefined;
}

export async function markGift(engine: Engine, raw: unknown) {
  const input = asObject(raw);
  const lineId = id(input, "line");
  const to = id(input, "to");
  const occasion = optionalText(input, "occasion");
  const book = await openBook(engine.store);
  if (!book.line(lineId)) throw notFound(`no line ${lineId}`);
  if (!book.people.some((p) => p.id === to)) throw notFound(`no person ${to}`);
  await unmark(engine, book, lineId, "marked again");
  await engine.store.insert("gifts", {
    id: engine.ids.next("gif"), line_id: lineId, to_person_id: to, occasion, removed_at: null, removed_why: null,
    created_at: engine.clock.now(),
  });
  return showLine(engine, lineId);
}

export async function unmarkGift(engine: Engine, raw: unknown) {
  const lineId = id(asObject(raw), "line");
  const book = await openBook(engine.store);
  if (!book.line(lineId)) throw notFound(`no line ${lineId}`);
  if (!(await unmark(engine, book, lineId, "unmarked"))) throw conflict("that line is not a gift");
  return showLine(engine, lineId);
}

export async function giftYear(engine: Engine, raw: unknown) {
  const input = asObject(raw);
  const year = wholeNumber(input.year, "year", 1900, 2999);
  const currency = checkCurrency(input.currency);
  const book = await openBook(engine.store);
  const money = (units: number) => formatAmount(units, currency);
  const gifts = giftsIn(book, currency).filter((g) => g.date.startsWith(`${year}-`));
  const people = book.people
    .map((person) => ({ person, gifts: gifts.filter((g) => g.to === person.id) }))
    .filter((entry) => entry.gifts.length > 0)
    .map((entry) => ({ ...entry, total: sum(entry.gifts.map((g) => g.amount)) }))
    .sort((a, b) => b.total - a.total);
  return {
    year, currency,
    total: money(sum(gifts.map((g) => g.amount))),
    people: people.map(({ person, gifts, total }) => ({
      id: person.id, name: person.name, total: money(total), count: gifts.length,
      gifts: gifts.map((g) => ({
        purchase: g.purchase, line: g.line, date: g.date, description: g.description, amount: money(g.amount),
        occasion: g.occasion,
      })),
    })),
  };
}

export async function giftPerson(engine: Engine, raw: unknown) {
  const input = asObject(raw);
  const personId = id(input, "person");
  const currency = checkCurrency(input.currency);
  const book = await openBook(engine.store);
  if (!book.people.some((p) => p.id === personId)) throw notFound(`no person ${personId}`);
  const years = new Map<number, { total: number; count: number }>();
  for (const gift of giftsIn(book, currency).filter((g) => g.to === personId)) {
    const year = Number(gift.date.slice(0, 4));
    const entry = years.get(year) ?? { total: 0, count: 0 };
    years.set(year, { total: entry.total + gift.amount, count: entry.count + 1 });
  }
  return [...years.keys()].sort((a, b) => a - b).map((year) => ({
    year, total: formatAmount(years.get(year)!.total, currency), count: years.get(year)!.count,
  }));
}
