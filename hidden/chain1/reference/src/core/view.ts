// How a purchase and a line are printed. The field names are part of the command contract.

import { purchaseTotal, returnedOnLine, sum, type Book } from "./book.ts";
import { formatAmount } from "./money.ts";
import { notFound } from "./errors.ts";
import type { LineRow, PurchaseRow, ShareRow } from "../storage/tables.ts";

function reasonOf(shares: ShareRow[]): object | null {
  if (shares.length === 0) return null;
  const first = shares[0];
  return first.decided_by === "rule" ? { by: "rule", rule: first.rule_id } : { by: "hand" };
}

export function lineView(book: Book, line: LineRow): Record<string, unknown> {
  const purchase = book.purchase(line.purchase_id);
  if (!purchase) throw notFound(`no purchase for line ${line.id}`);
  const money = (units: number) => formatAmount(units, purchase.currency);
  const shares = book.sharesOf(line.id);
  const gift = book.giftOf(line.id);
  return {
    id: line.id,
    description: line.description,
    quantity: line.quantity,
    amount: money(line.amount),
    shares: shares.map((s) =>
      s.person_id !== null ? { person: s.person_id, amount: money(s.amount) } : { project: s.project_id, amount: money(s.amount) }),
    returned: money(returnedOnLine(book, line.id)),
    reason: reasonOf(shares),
    gift: gift ? { to: gift.to_person_id, occasion: gift.occasion } : null,
    note: line.note,
  };
}

export function purchaseView(book: Book, purchase: PurchaseRow): Record<string, unknown> {
  const money = (units: number) => formatAmount(units, purchase.currency);
  const lines = book.linesOf(purchase.id);
  return {
    id: purchase.id,
    merchant: purchase.merchant,
    date: purchase.date,
    currency: purchase.currency,
    total: money(purchaseTotal(book, purchase.id)),
    lines: lines.map((l) => lineView(book, l)),
    returned: money(sum(lines.map((l) => returnedOnLine(book, l.id)))),
    duplicate_of: purchase.duplicate_of,
    undone: book.isUndone("purchase", purchase.id),
    reader: purchase.reader,
  };
}
