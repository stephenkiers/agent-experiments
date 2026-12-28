# T5 plan: rules, suggestions, reasons

## Steps

1. **Migration `004`.** Add `rules` (identity `seq`, `match`, exactly one of person or project). Add `assignment_decisions.rule_id` as a foreign key to `rules`, with a CHECK that it is set exactly when `decided_by='rule'`. No backfill.

2. **Keep `migrate` in numbered order** (ADR 0004). Make `003`'s `flagExisting` read only what exists at `003`: its line loading must not touch `rule_id` or `rules`.

3. **Storage.** In `store.ts`, type the decider as `{by:"person"} | {by:"rule", ruleId}`. Put rule queries in `postgres-rules.ts` and mirror them in the memory store. Add `reason` to `StoredLine`, derived from the latest decision for all line ids in one query. It is `null` if there are no shares. Translate `person` to `hand` in one place, and print it through `showLine`.

4. **`src/core/rules.ts`.** Move search's `fold` (`search.ts:23`) into a shared text module. Write one pure function returning the earliest-added rule whose folded `match` is in the folded description, using `includes` (no `RegExp` or `LIKE`). Use it everywhere rules are tested.

5. **Writes.** Make `replaceShares` take the decider. In `assign.ts`, `isAlready` counts as a repeat only if the last decision was also by a person. A hand choice matching a rule's target must record a new decision.

6. **`addPurchase`.** Read rules once per transaction. Lines without `for` get the winning rule, written through `replaceShares`. This covers receipts, whose parsing stays unchanged.

7. **Commands**, registered in `cli/commands.ts`:
   - `rule-add`: validate `match` with `asText` and store it as typed. Require exactly one of `person` or `project`, checked with `requireTarget`.
   - `rule-add` and `rule-list` share one output function that omits the unused target key.
   - `rule-apply`: in one write transaction, read rules and filter unshared lines of non-removed purchases to those a rule fits. Lock only those with `lockLine`, in one stable order (purchase, then line position). Re-check that each has no shares, assign through `replaceShares` (which places returns), and count actual assignments.

8. **`rule-suggest`.** Pure core function over non-removed purchases, under `store.read`.
   - Count lines with exactly one share and reason `hand`, including one-part splits.
   - Group by the folded form of `description.trim().toLowerCase()`. Print the unfolded key of the group's earliest line.
   - Require 3 or more lines, all with the identical target, and no fitting rule.
   - Sort by count descending, then plain string comparison (not `localeCompare`).

9. **Decision records.**
   - ADR 0011: rules also decide; revise the repeat rule; a hand "nobody" no longer protects a line from `rule-apply`.
   - ADR 0006: state that same "nobody" exception to "a person's choice always wins".

10. **Tests.**
    - Add `reason` to exact-output expectations.
    - Upgrade a database holding data at `002`, and migrate a fresh one.
    - Check that previously assigned lines read `hand`.
    - On Postgres, race `rule-apply` against `line-assign` and against itself.
    - Cover returns, a second run printing `0`, and literal `%`, `_`, `.*`.

## Easy to get wrong

- A hand-unassigned line is eligible for `rule-apply` again. Any existing share, including an earlier rule's, blocks it.
- `rule-add` changes no stored line.
- Zero-amount and fully returned lines with no shares are still eligible.
- Rule-assigned and split lines neither count toward nor block suggestions.
- Input `reason`, `rule` or `by` never sets the reason; `line-split`'s `by` remains only the split method.
- Error messages are fixed strings and never echo descriptions or matches.
- Do not add rule editing or removal.
