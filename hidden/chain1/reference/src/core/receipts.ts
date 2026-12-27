// Receipts: text handed in, read by a reader that is passed in, and added as a purchase.
// When the reader is down the engine says so and keeps the receipt waiting; it never guesses.

import { EngineError, invalid } from "./errors.ts";
import { asObject, text } from "./input.ts";
import { ReaderDown, type Engine, type ReceiptReader } from "./ports.ts";
import { createPurchase, showPurchase } from "./purchases.ts";
import type { ReceiptRow } from "../storage/tables.ts";

const DEFAULT_READER = "plain";

function readerNamed(engine: Engine, name: unknown): ReceiptReader {
  const reader = engine.readers.find((r) => r.name === (name ?? DEFAULT_READER));
  if (!reader) throw invalid(`reader must be one of ${engine.readers.map((r) => r.name).join(", ")}`);
  return reader;
}

/** Read the text and add the purchase. Raises ReaderDown, or EngineError when the text makes no sense. */
async function readAndAdd(engine: Engine, reader: ReceiptReader, content: string): Promise<string> {
  const receipt = await reader.read(content);
  return createPurchase(engine, receipt, reader.name);
}

/** `raw.file` is the path as the user gave it; `content` is the text of that file. */
export async function readReceipt(engine: Engine, raw: unknown, content: string) {
  const input = asObject(raw);
  const file = text(input, "file");
  const reader = readerNamed(engine, input.reader);
  const row: ReceiptRow = {
    id: engine.ids.next("rec"), file, reader: reader.name, text: content, status: "read", purchase_id: null,
    created_at: engine.clock.now(), settled_at: null,
  };
  try {
    row.purchase_id = await readAndAdd(engine, reader, content);
  } catch (error) {
    if (!(error instanceof ReaderDown)) throw error;
    await engine.store.insert("receipts", { ...row, status: "waiting" });
    throw new EngineError("reader_unavailable", `the ${reader.name} reader is down; the receipt is kept waiting`, true);
  }
  await engine.store.insert("receipts", { ...row, settled_at: row.created_at });
  return showPurchase(engine, row.purchase_id);
}

export async function listWaiting(engine: Engine) {
  return (await engine.store.all("receipts"))
    .filter((r) => r.status === "waiting")
    .map((r) => ({ id: r.id, file: r.file, reader: r.reader }));
}

export async function retryWaiting(engine: Engine) {
  const added: string[] = [];
  const failed: string[] = [];
  let waiting = 0;
  for (const row of (await engine.store.all("receipts")).filter((r) => r.status === "waiting")) {
    try {
      const purchaseId = await readAndAdd(engine, readerNamed(engine, row.reader), row.text);
      await engine.store.update("receipts", row.id, { status: "read", purchase_id: purchaseId, settled_at: engine.clock.now() });
      added.push(purchaseId);
    } catch (error) {
      if (error instanceof ReaderDown) {
        waiting += 1;
      } else if (error instanceof EngineError) {
        await engine.store.update("receipts", row.id, { status: "failed", settled_at: engine.clock.now() });
        failed.push(row.id);
      } else {
        throw error;
      }
    }
  }
  return { added, failed, waiting };
}

export async function listReaders(engine: Engine) {
  return Promise.all(engine.readers.map(async (r) => ({ name: r.name, up: await r.isUp() })));
}
