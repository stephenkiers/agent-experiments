// Suggested rules: what people keep doing by hand, offered as rules. A suggestion changes nothing.

import { livePurchases, openBook } from "./book.ts";
import type { Engine } from "./ports.ts";
import { firstRuleFor } from "./rules.ts";

const ENOUGH = 3;

interface Group {
  match: string;
  targets: Set<string>;
  count: number;
}

export async function suggestRules(engine: Engine) {
  const book = await openBook(engine.store);
  const groups = new Map<string, Group>();
  for (const purchase of livePurchases(book)) {
    for (const line of book.linesOf(purchase.id)) {
      const shares = book.sharesOf(line.id);
      if (shares.length !== 1 || shares[0].decided_by !== "hand") continue;
      const match = line.description.trim().toLowerCase();
      const who = shares[0].person_id !== null ? `person:${shares[0].person_id}` : `project:${shares[0].project_id}`;
      const group = groups.get(match) ?? { match, targets: new Set<string>(), count: 0 };
      group.targets.add(who);
      group.count += 1;
      groups.set(match, group);
    }
  }
  return [...groups.values()]
    .filter((g) => g.count >= ENOUGH && g.targets.size === 1 && !firstRuleFor(book, g.match))
    .sort((a, b) => b.count - a.count || (a.match < b.match ? -1 : a.match > b.match ? 1 : 0))
    .map((g) => {
      const [kind, id] = [...g.targets][0].split(/:(.*)/s);
      return { match: g.match, [kind]: id, count: g.count };
    });
}
