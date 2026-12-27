// The book: everything stored, read once per command and indexed, so the logic can ask plain
// questions (the lines of a purchase, the shares of a line now, what is undone).

import { allocate } from "./money.ts";
import type { Storage } from "../storage/storage.ts";
import type {
  GiftRow, LineRow, PersonRow, ProjectRow, PurchaseRow, ReturnRow, RuleRow, ShareRow, UndoRow,
} from "../storage/tables.ts";

export interface Book {
  people: PersonRow[];
  projects: ProjectRow[];
  /** Every purchase, in the order added, also removed and undone ones. */
  purchases: PurchaseRow[];
  /** Every rule, in the order added, also undone ones. */
  rules: RuleRow[];
  /** Undo marks that are open, in the order undone. */
  undos: UndoRow[];
  lines: LineRow[];
  purchase(id: string): PurchaseRow | undefined;
  line(id: string): LineRow | undefined;
  linesOf(purchaseId: string): LineRow[];
  /** The shares a line has now, in order. Replaced shares are left out. */
  sharesOf(lineId: string): ShareRow[];
  /** The returns of a line that count. Undone returns are left out. */
  returnsOf(lineId: string): ReturnRow[];
  giftOf(lineId: string): GiftRow | undefined;
  isUndone(kind: UndoRow["kind"], id: string): boolean;
  /** True when the purchase is neither removed nor undone. */
  isLive(purchase: PurchaseRow): boolean;
}

function groupBy<T>(rows: T[], key: (row: T) => string): Map<string, T[]> {
  const groups = new Map<string, T[]>();
  for (const row of rows) {
    const list = groups.get(key(row));
    if (list) list.push(row);
    else groups.set(key(row), [row]);
  }
  return groups;
}

export async function openBook(store: Storage): Promise<Book> {
  const people = await store.all("people");
  const projects = await store.all("projects");
  const purchases = await store.all("purchases");
  const lines = await store.all("lines");
  const shares = await store.all("shares");
  const returns = await store.all("returns");
  const rules = await store.all("rules");
  const gifts = await store.all("gifts");
  const undoRows = await store.all("undos");
  const undos = undoRows.filter((u) => u.redone_at === null);
  const undone = new Set(undos.map((u) => `${u.kind}:${u.subject_id}`));
  const purchaseById = new Map(purchases.map((p) => [p.id, p]));
  const lineById = new Map(lines.map((l) => [l.id, l]));
  const byPosition = (a: { position: number }, b: { position: number }) => a.position - b.position;
  const linesByPurchase = groupBy(lines, (l) => l.purchase_id);
  for (const list of linesByPurchase.values()) list.sort(byPosition);
  const sharesByLine = groupBy(shares.filter((s) => s.replaced_at === null), (s) => s.line_id);
  for (const list of sharesByLine.values()) list.sort(byPosition);
  const returnsByLine = groupBy(returns.filter((r) => !undone.has(`return:${r.id}`)), (r) => r.line_id);
  const giftByLine = new Map(gifts.filter((g) => g.removed_at === null).map((g) => [g.line_id, g]));

  return {
    people, projects, purchases, rules, undos, lines,
    purchase: (id) => purchaseById.get(id),
    line: (id) => lineById.get(id),
    linesOf: (id) => linesByPurchase.get(id) ?? [],
    sharesOf: (id) => sharesByLine.get(id) ?? [],
    returnsOf: (id) => returnsByLine.get(id) ?? [],
    giftOf: (id) => giftByLine.get(id),
    isUndone: (kind, id) => undone.has(`${kind}:${id}`),
    isLive: (p) => p.removed_at === null && !undone.has(`purchase:${p.id}`),
  };
}

export const sum = (numbers: number[]) => numbers.reduce((a, b) => a + b, 0);

export function purchaseTotal(book: Book, purchaseId: string): number {
  return sum(book.linesOf(purchaseId).map((l) => l.amount));
}

export function returnedOnLine(book: Book, lineId: string): number {
  return sum(book.returnsOf(lineId).map((r) => r.amount));
}

/** What a line is still worth: its amount less its returns. */
export function lineNet(book: Book, line: LineRow): number {
  return line.amount - returnedOnLine(book, line.id);
}

/**
 * What each share of a line is still worth. A return comes off the shares in proportion to their
 * amounts, by the one division rule (money.ts).
 */
export function shareNets(book: Book, line: LineRow): { share: ShareRow; net: number }[] {
  const shares = book.sharesOf(line.id);
  const off = allocate(returnedOnLine(book, line.id), shares.map((s) => s.amount)).parts;
  return shares.map((share, i) => ({ share, net: share.amount - off[i] }));
}

/** Live purchases, oldest date first; the same date in the order added. */
export function livePurchases(book: Book, includeUndone = false): PurchaseRow[] {
  const kept = book.purchases.filter((p) => p.removed_at === null && (includeUndone || !book.isUndone("purchase", p.id)));
  return kept
    .map((p, i) => ({ p, i }))
    .sort((a, b) => (a.p.date < b.p.date ? -1 : a.p.date > b.p.date ? 1 : a.i - b.i))
    .map((x) => x.p);
}
