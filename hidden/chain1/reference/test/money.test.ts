import assert from "node:assert/strict";
import { test } from "node:test";
import { allocate, formatAmount, parseAmount, parseThousandths } from "../src/core/money.ts";

test("amounts carry the decimals of their currency", () => {
  assert.equal(parseAmount("12.50", "USD"), 1250);
  assert.equal(parseAmount("1200", "JPY"), 1200);
  assert.equal(parseAmount("1.250", "KWD"), 1250);
  assert.equal(formatAmount(5, "USD"), "0.05");
  assert.equal(formatAmount(0, "JPY"), "0");
  assert.equal(formatAmount(1250, "KWD"), "1.250");
});

test("an amount written with other decimals is refused", () => {
  for (const [text, currency] of [["12.5", "USD"], ["12.500", "USD"], ["1200.00", "JPY"], ["1.25", "KWD"], ["-1.00", "USD"]]) {
    assert.throws(() => parseAmount(text, currency), { code: "invalid_input" });
  }
  assert.throws(() => parseAmount(12.5, "USD"), { code: "invalid_input" });
});

test("a division adds up, and leftover units go to the first parts in order", () => {
  assert.deepEqual(allocate(1000, [1, 1, 1]), { parts: [334, 333, 333], leftover: 1 });
  assert.deepEqual(allocate(1000, [2, 1]).parts, [667, 333]);
  assert.deepEqual(allocate(5, [50, 50]).parts, [3, 2]);
  assert.deepEqual(allocate(1, [1, 1]).parts, [1, 0]);
  assert.deepEqual(allocate(0, [0]).parts, [0]);
});

test("a search bound takes 0, 2 or 3 decimals", () => {
  assert.equal(parseThousandths("1000"), 1000000);
  assert.equal(parseThousandths("1000.00"), 1000000);
  assert.equal(parseThousandths("1.250"), 1250);
  assert.throws(() => parseThousandths("5.5"), { code: "invalid_input" });
});
