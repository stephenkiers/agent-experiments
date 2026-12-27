// Rules: a line whose description contains a rule's text is assigned to the rule's person or project.

import { livePurchases, openBook, type Book } from "./book.ts";
import { recordDecision } from "./decisions.ts";
import { asObject, target, text } from "./input.ts";
import type { Engine } from "./ports.ts";
import { checkTarget, insertShares } from "./shares.ts";
import type { RuleRow } from "../storage/tables.ts";

export function ruleView(rule: RuleRow) {
  const who = rule.person_id !== null ? { person: rule.person_id } : { project: rule.project_id };
  return { id: rule.id, match: rule.match, ...who };
}

export const fits = (rule: RuleRow, description: string) => description.toLowerCase().includes(rule.match.toLowerCase());

export function activeRules(book: Book): RuleRow[] {
  return book.rules.filter((r) => !book.isUndone("rule", r.id));
}

/** The earliest-added rule in force that fits the description. */
export function firstRuleFor(book: Book, description: string): RuleRow | undefined {
  return activeRules(book).find((r) => fits(r, description));
}

export async function addRule(engine: Engine, raw: unknown) {
  const input = asObject(raw);
  const match = text(input, "match");
  const who = target(input);
  checkTarget(await openBook(engine.store), who);
  const row: RuleRow = {
    id: engine.ids.next("rul"), match, person_id: who.person, project_id: who.project, created_at: engine.clock.now(),
  };
  await engine.store.insert("rules", row);
  return ruleView(row);
}

export async function listRules(engine: Engine) {
  return activeRules(await openBook(engine.store)).map(ruleView);
}

/** Run the rules over every stored line that is for nobody. A line that is for somebody is never touched. */
export async function applyRules(engine: Engine) {
  const book = await openBook(engine.store);
  let assigned = 0;
  for (const purchase of livePurchases(book)) {
    for (const line of book.linesOf(purchase.id)) {
      if (book.sharesOf(line.id).length > 0) continue;
      const rule = firstRuleFor(book, line.description);
      if (!rule) continue;
      await insertShares(engine, line.id, [{ person: rule.person_id, project: rule.project_id, amount: line.amount }],
        { by: "rule", rule: rule.id });
      await recordDecision(engine, "rule_assignment", line.id, rule.id, `the description contains "${rule.match}"`);
      assigned += 1;
    }
  }
  return { assigned };
}
