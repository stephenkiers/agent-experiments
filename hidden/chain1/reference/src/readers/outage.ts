// Stands in for a reader service being out of order: wraps a reader so that it is down when told so.

import { ReaderDown, type ReceiptReader } from "../core/ports.ts";

export function withOutage(reader: ReceiptReader, isDown: () => boolean): ReceiptReader {
  return {
    name: reader.name,
    isUp: async () => !isDown() && (await reader.isUp()),
    read: async (text) => {
      if (isDown()) throw new ReaderDown(`${reader.name} is down`);
      return reader.read(text);
    },
  };
}

/** The names in a list such as "plain,columns". */
export function namesIn(list: string | undefined): Set<string> {
  return new Set((list ?? "").split(",").map((n) => n.trim()).filter((n) => n !== ""));
}
