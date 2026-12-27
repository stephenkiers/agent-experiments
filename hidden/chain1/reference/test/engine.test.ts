import assert from "node:assert/strict";
import { test } from "node:test";
import { assignLine, splitLine } from "../src/core/assign.ts";
import { makeBackup, restoreBackup } from "../src/core/backup.ts";
import { listDuplicates, resolveDuplicate } from "../src/core/duplicates.ts";
import { giftYear, markGift } from "../src/core/gifts.ts";
import { addPerson, addProject } from "../src/core/people.ts";
import { addPurchase, listPurchases } from "../src/core/purchases.ts";
import { listWaiting, readReceipt, retryWaiting } from "../src/core/receipts.ts";
import { addReturn } from "../src/core/returns.ts";
import { addRule, applyRules } from "../src/core/rules.ts";
import { statement } from "../src/core/statement.ts";
import { suggestRules } from "../src/core/suggest.ts";
import { totals } from "../src/core/totals.ts";
import { redo, undo } from "../src/core/undo.ts";
import { testEngine, usd } from "./standins.ts";

type Any = any; // eslint-disable-line

test("a split adds up and totals follow it, after a return too", async () => {
  const engine = testEngine();
  const ana = await addPerson(engine, { name: "Ana" });
  const kitchen = await addProject(engine, { name: "Kitchen" });
  const purchase: Any = await addPurchase(engine, usd([{ description: "Dinner", amount: "10.00" }]));
  const line: Any = await splitLine(engine, {
    line: purchase.lines[0].id, by: "share", parts: [{ person: ana.id, value: 2 }, { project: kitchen.id, value: 1 }],
  });
  assert.deepEqual(line.shares.map((s: Any) => s.amount), ["6.67", "3.33"]);
  await addReturn(engine, { line: line.id, amount: "1.00", date: "2026-03-20" });
  const sums: Any = await totals(engine, { currency: "USD" });
  assert.equal(sums.total, "9.00");
  assert.equal(sums.people[0].total, "6.00");
  assert.equal(sums.projects[0].total, "3.00");
});

test("a rule assigns with its reason, and a hand choice wins", async () => {
  const engine = testEngine();
  const ana = await addPerson(engine, { name: "Ana" });
  const ben = await addPerson(engine, { name: "Ben" });
  const rule = await addRule(engine, { match: "oat milk", person: ana.id });
  const purchase: Any = await addPurchase(engine, usd([{ description: "Organic Oat Milk", amount: "4.00" }]));
  assert.deepEqual(purchase.lines[0].reason, { by: "rule", rule: rule.id });
  const line: Any = await assignLine(engine, { line: purchase.lines[0].id, person: ben.id });
  assert.deepEqual(line.reason, { by: "hand" });
  assert.deepEqual(await applyRules(engine), { assigned: 0 });
  const decisions = await engine.store.all("decisions");
  assert.equal(decisions.filter((d) => d.kind === "rule_assignment").length, 1);
});

test("three hand assignments of one description are suggested as a rule", async () => {
  const engine = testEngine();
  const ana = await addPerson(engine, { name: "Ana" });
  for (const day of ["01", "02", "03"]) {
    await addPurchase(engine, usd([{ description: "Oat Milk", amount: "4.00", for: { person: ana.id } }], { date: `2026-03-${day}` }));
  }
  assert.deepEqual(await suggestRules(engine), [{ match: "oat milk", person: ana.id, count: 3 }]);
});

test("a duplicate is flagged; removing it marks it and keeps the row", async () => {
  const engine = testEngine();
  const first: Any = await addPurchase(engine, usd([{ description: "Bread", amount: "3.50" }]));
  const second: Any = await addPurchase(engine, usd([{ description: "Loaf", amount: "3.50" }], { merchant: " corner market " }));
  assert.equal(second.duplicate_of, first.id);
  await resolveDuplicate(engine, { purchase: second.id, keep: false });
  assert.deepEqual(await listDuplicates(engine), []);
  assert.equal(((await listPurchases(engine, {})) as Any[]).length, 1);
  assert.equal((await engine.store.all("purchases")).length, 2);
});

test("undo hides a purchase, redo brings it back, and a backup restores into a new store", async () => {
  const engine = testEngine();
  const purchase: Any = await addPurchase(engine, usd([{ description: "Bread", amount: "3.50" }]));
  await undo(engine, { purchase: purchase.id, why: "wrong day" });
  assert.deepEqual(await listPurchases(engine, {}), []);
  const backup = JSON.parse(JSON.stringify(await makeBackup(engine)));
  const fresh = testEngine();
  await restoreBackup(fresh, backup);
  assert.deepEqual(await listPurchases(fresh, { include_undone: true }), await listPurchases(engine, { include_undone: true }));
  await assert.rejects(restoreBackup(fresh, backup), { code: "conflict" });
  await redo(engine, { purchase: purchase.id });
  assert.equal(((await listPurchases(engine, {})) as Any[]).length, 1);
});

test("a receipt waits while its reader is down and is read on retry", async () => {
  const engine = testEngine();
  engine.down.add("columns");
  const content = "Corner Market|2026-03-14|JPY\nTea|1|300\nTOTAL|300\n";
  await assert.rejects(readReceipt(engine, { file: "r.txt", reader: "columns" }, content), { code: "reader_unavailable" });
  assert.equal(((await listWaiting(engine)) as Any[]).length, 1);
  engine.down.clear();
  const result = await retryWaiting(engine);
  assert.equal(result.added.length, 1);
  assert.equal(((await listPurchases(engine, {})) as Any[])[0].total, "300");
});

test("gifts by year and a statement use what is left after returns", async () => {
  const engine = testEngine();
  const ana = await addPerson(engine, { name: "Ana" });
  const purchase: Any = await addPurchase(engine, usd([{ description: "Scarf", amount: "30.00", for: { person: ana.id } }]));
  await markGift(engine, { line: purchase.lines[0].id, to: ana.id, occasion: "birthday" });
  await addReturn(engine, { line: purchase.lines[0].id, amount: "5.00", date: "2026-03-20" });
  const year: Any = await giftYear(engine, { year: 2026, currency: "USD" });
  assert.equal(year.total, "25.00");
  const month: Any = await statement(engine, { person: ana.id, month: "2026-03", currency: "USD" });
  assert.equal(month.total, "25.00");
  assert.deepEqual(month.gifts, { count: 1, total: "25.00" });
});
