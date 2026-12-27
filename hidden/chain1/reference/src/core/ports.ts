// What the core needs from outside. Each is passed in; each has a stand-in for tests.

import type { Storage } from "../storage/storage.ts";

export interface Clock {
  /** The present moment as an ISO-8601 string. */
  now(): string;
}

export interface IdSource {
  /** A new id that was never given out before. `kind` is a short prefix such as "pur". */
  next(kind: string): string;
}

export interface ReceiptLine {
  description: string;
  quantity: number;
  amount: string;
}

export interface ReceiptContent {
  merchant: string;
  date: string;
  currency: string;
  lines: ReceiptLine[];
}

/** Raised by a reader that is out of service. The engine then keeps the receipt waiting. */
export class ReaderDown extends Error {}

export interface ReceiptReader {
  name: string;
  isUp(): Promise<boolean>;
  /** Turn receipt text into content. Raises ReaderDown when out of service, EngineError when the text makes no sense. */
  read(text: string): Promise<ReceiptContent>;
}

export interface Engine {
  store: Storage;
  clock: Clock;
  ids: IdSource;
  /** In the order they are listed to the user. */
  readers: ReceiptReader[];
}
