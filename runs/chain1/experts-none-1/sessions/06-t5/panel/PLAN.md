# Plan: T5 rules, reasons and suggestions

1. **Migration** (`src/store.ts` migrations): append migration 3 and leave 1 and 2 unedited.
   - Add `rules`: `id` from the `ids` sequence, `match` text, `person_id`/`project_id` foreign keys, and `CHECK (num_nonnulls(person_id, project_id) = 1)`.
   - Add a nullable `lines.rule_id REFERENCES rules`. No other provenance column and no backfill.
2. **Matcher** (new `src/rules.ts`): move `fold` here from `src/store.ts`. Add a pure function returning the lowest-id rule where `fold(description).includes(fold(match))`.
3. **One assignment writer** (`src/store.ts`): replace a line's shares and set `rule_id` together. `addPurchase`, `assignLine` (including unassign) and `splitLine` all use it. Hand writes clear `rule_id`.
4. **Reason** (`loadLines`): derive it. No shares gives `null`; shares with `rule_id` give `rule`; otherwise `hand`.
5. **Adding purchases** (`addPurchase`, which also serves `receipt-read`): after the advisory lock, load rules once. For lines without `for`, write one share of the full line amount.
6. **`rule-add`**: validate `match` with `check.text` and store it untrimmed. Parse the target with `check.target` (neither or both is `invalid_input`), then check it with `requireRow`/`PARTIES`. Print only the target key the rule has. Duplicate rules are allowed.
7. **`rule-list`**: read-only, ordered by numeric id.
8. **`rule-apply`**, in one transaction:
   - Lock non-removed purchases `FOR UPDATE` in id order and keep the returned ids.
   - In a **separate** statement, select lines with no shares where `purchase_id = ANY(locked ids)`.
   - Match in JavaScript and bulk-write with arrays through `unnest`, using the same writer semantics (provide a bulk form beside the single writer).
   - Count only lines actually assigned.
9. **`rule-suggest`** (read-only):
   - Query lines from non-removed purchases with exactly one share and null `rule_id`, including one-part splits.
   - In a pure function, group by `fold(description with only U+0020 stripped from both ends)`.
   - Keep groups with at least 3 lines (named constant), a single identical target, and no rule fitting the stripped description.
   - `match` is the earliest line's stripped description, lower-cased.
   - Sort by count descending, then plain string comparison of `match`.
   - Print only `match`, the target key and `count`.
10. **Tests**:
    - Upgrade a populated `migrate(db, 2)` database; old assigned lines read `hand`.
    - Rule → hand → unassign → `rule-apply`; a second apply prints 0.
    - `%`, `_` and capitals in `match`.
    - Removed purchases.
    - `rule-apply` concurrent with `line-assign`.
    - Update whole-line comparisons such as `test/commands.test.ts:113`.

## Easily got wrong

- "For nobody" means **no share rows**. Zero-amount and split shares count as assigned.
- Never use `LIKE`, `ILIKE` or a regex for matching.
- Open duplicates and returned lines are treated normally by apply and suggest. Only removed purchases are excluded.
- A single locking query with `NOT EXISTS`, or re-querying all purchases after locking, can give a line two shares.
- Unassigned, split and rule-assigned lines neither count towards nor veto a suggestion. One hand line with another target does veto it.
- Judge suggestion groups independently: don't merge `milk` with `oat milk`. `count` is the group size, not the rule's reach.
