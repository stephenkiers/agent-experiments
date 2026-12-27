// Money. Every amount is a whole number of the currency's smallest unit (1 cent, 1 yen, 0.001 dinar).
// No floating-point number holds money. The rule for leftover units when an amount is divided is
// here and nowhere else: see `allocate`.

import { invalid } from "./errors.ts";

const DECIMALS: Record<string, number> = { JPY: 0, KRW: 0, KWD: 3, BHD: 3 };
const DEFAULT_DECIMALS = 2;

export function checkCurrency(value: unknown): string {
  if (typeof value !== "string" || !/^[A-Z]{3}$/.test(value)) throw invalid("currency must be three capital letters");
  return value;
}

export function decimalsOf(currency: string): number {
  return DECIMALS[currency] ?? DEFAULT_DECIMALS;
}

/** Text to smallest units. The text must carry exactly the decimals of the currency. */
export function parseAmount(value: unknown, currency: string): number {
  const decimals = decimalsOf(currency);
  const shape = decimals === 0 ? /^\d+$/ : new RegExp(`^\\d+\\.\\d{${decimals}}$`);
  if (typeof value !== "string" || !shape.test(value)) {
    throw invalid(`an amount in ${currency} is a string with exactly ${decimals} decimals`);
  }
  const units = Number(value.replace(".", ""));
  if (!Number.isSafeInteger(units)) throw invalid("amount is too large");
  return units;
}

export function formatAmount(units: number, currency: string): string {
  const decimals = decimalsOf(currency);
  if (decimals === 0) return String(units);
  const digits = String(units).padStart(decimals + 1, "0");
  return `${digits.slice(0, -decimals)}.${digits.slice(-decimals)}`;
}

/** An amount not tied to a currency (a search bound): 0, 2 or 3 decimals, as thousandths. */
export function parseThousandths(value: unknown): number {
  if (typeof value !== "string" || !/^\d+(\.\d{2}|\.\d{3})?$/.test(value)) {
    throw invalid("a bound is an amount with 0, 2 or 3 decimals");
  }
  const [whole, fraction = ""] = value.split(".");
  return Number(whole + fraction.padEnd(3, "0"));
}

export function toThousandths(units: number, currency: string): number {
  return units * 10 ** (3 - decimalsOf(currency));
}

export interface Allocation {
  parts: number[];
  /** How many leftover units were handed out, one each, to the first parts in order. */
  leftover: number;
}

/**
 * Divide `total` by `weights`. Each part is rounded down to a whole unit; the units left over go
 * one each to the parts in the order given, starting with the first. The parts add up to `total`.
 */
export function allocate(total: number, weights: number[]): Allocation {
  const sum = weights.reduce((a, b) => a + BigInt(b), 0n);
  if (sum === 0n) return { parts: weights.map(() => 0), leftover: 0 };
  const parts = weights.map((w) => Number((BigInt(total) * BigInt(w)) / sum));
  const leftover = total - parts.reduce((a, b) => a + b, 0);
  for (let i = 0; i < leftover; i++) parts[i % parts.length] += 1;
  return { parts, leftover };
}
