// Duplicates: a purchase that looks like a copy of an earlier one is flagged, and a person settles it.

import { openBook, purchaseTotal, type Book } from "./book.ts";
import { recordDecision } from "./decisions.ts";
import { conflict, invalid, notFound } from "./errors.ts";
import { asObject, flag, id } from "./input.ts";
import type { Engine } from "./ports.ts";

const sameMerchant = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase();

interface Candidate {
  id: string;
  merchant: string;
  date: string;
  currency: string;
  total: number;
}

/** `book` is the state before the new purchase was added. */
export async function flagIfDuplicate(engine: Engine, book: Book, added: Candidate): Promise<void> {
  const earlier = book.purchases.find((p) =>
    book.isLive(p) && p.date === added.date && p.currency === added.currency &&
    sameMerchant(p.merchant, added.merchant) && purchaseTotal(book, p.id) === added.total);
  if (!earlier) return;
  await engine.store.update("purchases", added.id, { duplicate_of: earlier.id });
  await recordDecision(engine, "duplicate_flag", added.id, "duplicate-check",
    `same merchant, date, currency and total as ${earlier.id}`);
}

export async function listDuplicates(engine: Engine) {
  const book = await openBook(engine.store);
  return book.purchases
    .filter((p) => book.isLive(p) && p.duplicate_of !== null)
    .map((p) => ({ purchase: p.id, duplicate_of: p.duplicate_of }));
}

export async function resolveDuplicate(engine: Engine, raw: unknown) {
  const input = asObject(raw);
  const purchaseId = id(input, "purchase");
  const keep = flag(input, "keep");
  if (keep === null) throw invalid("keep must be true or false");
  const book = await openBook(engine.store);
  const purchase = book.purchase(purchaseId);
  if (!purchase) throw notFound(`no purchase ${purchaseId}`);
  if (!book.isLive(purchase) || purchase.duplicate_of === null) throw conflict("that purchase is not an open duplicate case");
  if (keep) {
    await engine.store.update("purchases", purchaseId, { duplicate_of: null });
  } else {
    await engine.store.update("purchases", purchaseId, {
      removed_at: engine.clock.now(), removed_why: `duplicate of ${purchase.duplicate_of}`,
    });
  }
  await recordDecision(engine, "duplicate_resolved", purchaseId, "hand", keep ? "kept as a real purchase" : "removed as a mistake");
  return { purchase: purchaseId, kept: keep };
}
