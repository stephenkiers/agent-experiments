// Adding up: what each person and project comes to in one currency, after returns.

import { lineNet, livePurchases, openBook, shareNets, type Book } from "./book.ts";
import { asObject } from "./input.ts";
import { checkCurrency, formatAmount } from "./money.ts";
import type { Engine } from "./ports.ts";

export interface Sums {
  total: number;
  unassigned: number;
  people: Map<string, number>;
  projects: Map<string, number>;
}

export function addUp(book: Book, currency: string): Sums {
  const sums: Sums = { total: 0, unassigned: 0, people: new Map(), projects: new Map() };
  for (const purchase of livePurchases(book)) {
    if (purchase.currency !== currency) continue;
    for (const line of book.linesOf(purchase.id)) {
      const net = lineNet(book, line);
      sums.total += net;
      const nets = shareNets(book, line);
      if (nets.length === 0) sums.unassigned += net;
      for (const { share, net: part } of nets) {
        const [map, key] = share.person_id !== null ? [sums.people, share.person_id] : [sums.projects, share.project_id!];
        map.set(key, (map.get(key) ?? 0) + part);
      }
    }
  }
  return sums;
}

export async function totals(engine: Engine, raw: unknown) {
  const currency = checkCurrency(asObject(raw).currency);
  const book = await openBook(engine.store);
  const sums = addUp(book, currency);
  const money = (units: number) => formatAmount(units, currency);
  return {
    currency,
    total: money(sums.total),
    unassigned: money(sums.unassigned),
    people: book.people.map((p) => ({ id: p.id, name: p.name, total: money(sums.people.get(p.id) ?? 0) })),
    projects: book.projects.map((p) => ({ id: p.id, name: p.name, total: money(sums.projects.get(p.id) ?? 0) })),
  };
}
