# T2 plan: `line-split`

1. **Migration.** Add `002_*.sql`; don't edit `001`. Add nullable `split_method text` (no enum or CHECK list) to `assignment_decisions`. Add `decision_parts`: decision seq, position, person or project (foreign keys, exactly one), value (cents for `amount`), and nullable `leftover_reason`, set to "leftover cents, in the order given" on parts given an extra cent. Existing rows stay valid.

2. **Store** (`store.ts`, `postgres.ts`, `memory.ts`). Make a decision `{kind:"whole", target|null}` or `{kind:"split", method, parts}`. `by` already means who decided, so use `method`. A split is one decision row with no single target, plus its parts. Replace `hasDecision` with `lastDecision`. `lineHistory` returns parts and leftover reasons.

3. **Arithmetic** (`money.ts`). Add pure `allocate(cents, weights: bigint[])`: multiply before dividing, floor, then give leftover cents from the first part. The divisor is the sum of weights. `amount` values bypass it.

4. **Shared replacement.** Put one core function in its own module: retire current shares, add new ones in part order with one timestamp, record the decision. Splits retire with reason "split by a person".

5. **Command** (`src/core/split.ts`, registered in `src/cli/commands.ts`). Define the four methods in one `Map`. Before touching the database, check:
   - `parts` is an array of 1–1,000 objects; check the length first.
   - Each has exactly one of `person`/`project` (use `asTarget`); `null` is invalid; ignore unknown fields.
   - No duplicate (kind, id).
   - Numeric values are JSON integers, never coerced: `share` 1–1,000,000; `percent` 1–100, totalling 100; `quantity` a safe integer ≥1.
   - `amount` values use `parseAmount`; `"0.00"` is allowed.

6. **Write,** in one `store.write`: `lockLine`; missing line → `not_found`; `requireTarget` for every part; then check the `quantity`/`amount` sum against the locked line (`invalid_input`). If method, targets, values and order equal the last decision, write nothing and print the line. Otherwise allocate and replace. Check the line id with `isStorable`.

7. **`line-assign`** (`assign.ts`). Use the shared function. Make `isAlready` compare decisions: after a split, even a one-part one, any assign (including to nobody) is new.

8. **Readers.** `showLine` and `totals` should need no split-specific code. Verify they handle several shares, in insertion order.

9. **Tests.**
   - All five ticket examples; one full-output run of `./bin/engine line-split` in `cli.test.ts`, plus failure exit code and shape.
   - Rejected splits over an existing split leave shares and history untouched.
   - Repeats, reassignment, `totals`, split history on both stores.
   - On real Postgres: concurrent split/assign leaves one live set summing to the amount; migrating `001`-only data with assignments changes nothing, including on a second run.
   - In `store.test.ts`, assert decision `kind` explicitly, not `target?.kind ?? null`.

10. **Docs.** README: command, four methods, rounding, both limits (1,000 parts; `share` 1,000,000), and "run `migrate` after upgrading, before any other command". Overwrite ADR 0011: lines may have several shares; say how the line lock keeps their sum correct.

## Easily got wrong
- A split must never read as "for nobody".
- Keep `0.00` shares, including every share of a `0.00` line.
- Leftover cents go by given order, not largest remainder.
- `toString` or `__proto__` as `by` must give `invalid_input`, not `internal_error`.
- Compare decisions, not resulting cents, to detect repeats.
