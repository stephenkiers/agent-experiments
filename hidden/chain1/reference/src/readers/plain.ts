// The `plain` receipt reader: three header lines, then `<quantity> x <description> = <amount>` lines.

import { invalid } from "../core/errors.ts";
import type { ReceiptContent, ReceiptReader } from "../core/ports.ts";

const ITEM = /^(\d+)\s*x\s+(.+?)\s*=\s*(\S+)$/;

function header(line: string | undefined, name: string): string {
  const match = line?.match(new RegExp(`^${name}:\\s*(.+)$`));
  if (!match) throw invalid(`a plain receipt needs a "${name}:" line`);
  return match[1].trim();
}

export function readPlain(text: string): ReceiptContent {
  const rows = text.split(/\r?\n/).map((r) => r.trim()).filter((r) => r !== "");
  const merchant = header(rows[0], "merchant");
  const date = header(rows[1], "date");
  const currency = header(rows[2], "currency");
  const lines = rows.slice(3).map((row) => {
    const match = row.match(ITEM);
    if (!match) throw invalid(`cannot read the receipt line "${row}"`);
    return { quantity: Number(match[1]), description: match[2], amount: match[3] };
  });
  return { merchant, date, currency, lines };
}

export const plainReader: ReceiptReader = {
  name: "plain",
  isUp: async () => true,
  read: async (text) => readPlain(text),
};
