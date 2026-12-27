// Adding and reading purchases.

import { livePurchases, openBook, type Book } from "./book.ts";
import { flagIfDuplicate } from "./duplicates.ts";
import { invalid, notFound } from "./errors.ts";
import { asObject, date, flag, id, target, text, wholeNumber, type Input } from "./input.ts";
import { checkCurrency, parseAmount } from "./money.ts";
import type { Engine } from "./ports.ts";
import { firstRuleFor } from "./rules.ts";
import { recordDecision } from "./decisions.ts";
import { BY_HAND, checkTarget, insertShares } from "./shares.ts";
import { purchaseView } from "./view.ts";

interface NewLine {
  description: string;
  quantity: number;
  amount: number;
  person: string | null;
  project: string | null;
}

function readLine(raw: unknown, index: number, currency: string, book: Book): NewLine {
  const line = asObject(raw);
  const description = text(line, "description");
  const quantity = line.quantity === undefined ? 1 : wholeNumber(line.quantity, `lines[${index}].quantity`, 1);
  const amount = parseAmount(line.amount, currency);
  const who = line.for === undefined || line.for === null ? { person: null, project: null } : target(asObject(line.for));
  checkTarget(book, who);
  return { description, quantity, amount, ...who };
}

/** Add a purchase. `reader` is the name of the reader it came through, or null when typed in. */
export async function createPurchase(engine: Engine, raw: unknown, reader: string | null): Promise<string> {
  const input: Input = asObject(raw);
  const merchant = text(input, "merchant");
  const day = date(input.date, "date");
  const currency = checkCurrency(input.currency);
  if (!Array.isArray(input.lines) || input.lines.length === 0) throw invalid("lines must hold at least one line");
  const book = await openBook(engine.store);
  const lines = input.lines.map((raw, i) => readLine(raw, i, currency, book));

  const now = engine.clock.now();
  const purchaseId = engine.ids.next("pur");
  await engine.store.insert("purchases", {
    id: purchaseId, merchant, date: day, currency, reader, duplicate_of: null, removed_at: null, removed_why: null,
    created_at: now,
  });
  for (const [position, line] of lines.entries()) {
    const lineId = engine.ids.next("lin");
    await engine.store.insert("lines", {
      id: lineId, purchase_id: purchaseId, position, description: line.description, quantity: line.quantity,
      amount: line.amount, note: null,
    });
    const whole = { person: line.person, project: line.project, amount: line.amount };
    if (line.person !== null || line.project !== null) {
      await insertShares(engine, lineId, [whole], BY_HAND);
      continue;
    }
    const rule = firstRuleFor(book, line.description);
    if (rule) {
      await insertShares(engine, lineId, [{ person: rule.person_id, project: rule.project_id, amount: line.amount }],
        { by: "rule", rule: rule.id });
      await recordDecision(engine, "rule_assignment", lineId, rule.id, `the description contains "${rule.match}"`);
    }
  }
  const total = lines.reduce((a, l) => a + l.amount, 0);
  await flagIfDuplicate(engine, book, { id: purchaseId, merchant, date: day, currency, total });
  return purchaseId;
}

export async function showPurchase(engine: Engine, purchaseId: string) {
  const book = await openBook(engine.store);
  const purchase = book.purchase(purchaseId);
  if (!purchase) throw notFound(`no purchase ${purchaseId}`);
  return purchaseView(book, purchase);
}

export async function addPurchase(engine: Engine, input: unknown) {
  return showPurchase(engine, await createPurchase(engine, input, null));
}

export async function getPurchase(engine: Engine, input: unknown) {
  return showPurchase(engine, id(asObject(input), "id"));
}

export async function listPurchases(engine: Engine, input: unknown) {
  const includeUndone = flag(asObject(input), "include_undone") === true;
  const book = await openBook(engine.store);
  return livePurchases(book, includeUndone).map((p) => purchaseView(book, p));
}

