// The `columns` receipt reader: `merchant|date|currency`, then `description|quantity|amount` lines,
// then `TOTAL|sum`. The total must be the sum of the items.

import { invalid } from "../core/errors.ts";
import { checkCurrency, parseAmount } from "../core/money.ts";
import type { ReceiptContent, ReceiptReader } from "../core/ports.ts";

export function readColumns(text: string): ReceiptContent {
  const rows = text.split(/\r?\n/).map((r) => r.trim()).filter((r) => r !== "").map((r) => r.split("|").map((c) => c.trim()));
  if (rows.length < 3) throw invalid("a columns receipt needs a first line, items and a TOTAL line");
  const [head, ...rest] = rows;
  const last = rest.pop()!;
  if (head.length !== 3) throw invalid("the first line is merchant|date|currency");
  const [merchant, date, currency] = head;
  checkCurrency(currency);
  if (last.length !== 2 || last[0] !== "TOTAL") throw invalid("the last line is TOTAL|sum");
  const lines = rest.map((cells) => {
    if (cells.length !== 3 || !/^\d+$/.test(cells[1])) throw invalid("an item line is description|quantity|amount");
    return { description: cells[0], quantity: Number(cells[1]), amount: cells[2] };
  });
  const sum = lines.reduce((a, l) => a + parseAmount(l.amount, currency), 0);
  if (sum !== parseAmount(last[1], currency)) throw invalid("the TOTAL is not the sum of the items");
  return { merchant, date, currency, lines };
}

export const columnsReader: ReceiptReader = {
  name: "columns",
  isUp: async () => true,
  read: async (text) => readColumns(text),
};
