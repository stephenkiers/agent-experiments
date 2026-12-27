// A person's statement for one month in one currency.

import { livePurchases, openBook, shareNets, sum } from "./book.ts";
import { invalid, notFound } from "./errors.ts";
import { giftsIn } from "./gifts.ts";
import { asObject, id } from "./input.ts";
import { checkCurrency, formatAmount } from "./money.ts";
import type { Engine } from "./ports.ts";

export async function statement(engine: Engine, raw: unknown) {
  const input = asObject(raw);
  const personId = id(input, "person");
  const month = input.month;
  if (typeof month !== "string" || !/^\d{4}-(0[1-9]|1[0-2])$/.test(month)) throw invalid("month must be written YYYY-MM");
  const currency = checkCurrency(input.currency);
  const book = await openBook(engine.store);
  const person = book.people.find((p) => p.id === personId);
  if (!person) throw notFound(`no person ${personId}`);
  const money = (units: number) => formatAmount(units, currency);
  const inMonth = (date: string) => date.startsWith(`${month}-`);

  const items: { amount: number; view: Record<string, unknown> }[] = [];
  for (const purchase of livePurchases(book)) {
    if (purchase.currency !== currency || !inMonth(purchase.date)) continue;
    for (const line of book.linesOf(purchase.id)) {
      for (const { share, net } of shareNets(book, line)) {
        if (share.person_id !== personId) continue;
        items.push({
          amount: net,
          view: {
            purchase: purchase.id, line: line.id, date: purchase.date, merchant: purchase.merchant,
            description: line.description, amount: money(net), note: line.note,
          },
        });
      }
    }
  }
  const gifts = giftsIn(book, currency).filter((g) => g.to === personId && inMonth(g.date));
  return {
    person: { id: person.id, name: person.name },
    month, currency,
    total: money(sum(items.map((i) => i.amount))),
    items: items.map((i) => i.view),
    gifts: { count: gifts.length, total: money(sum(gifts.map((g) => g.amount))) },
  };
}
