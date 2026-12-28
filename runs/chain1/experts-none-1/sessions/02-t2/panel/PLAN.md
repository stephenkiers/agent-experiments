# Plan: `line-split`

1. **Allocation (`money.ts`).** Add a pure `allocate(total, weights, denominator)`, all `bigint`. Floor each `total * weight / denominator`, then give the leftover cents one each from the first part onward (not by largest remainder). The denominator is the sum of values for `share`, 100 for `percent`, and the line quantity for `quantity`. `amount` uses the parsed cents directly.

2. **Input checks (in `prepare`, before touching the database).** Failures here are `invalid_input`.
   - `line` is a string.
   - `by` is compared against the four literal strings. Don't look it up on a plain object, where `"toString"` would pass.
   - `parts` is a non-empty array of plain objects.
   - Each part has exactly one of `person` or `project`, as a string. Reuse `check.target`, and reject `null`.
   - No (kind, id) pair appears twice.
   - `share` and `quantity` values are numbers, `Number.isSafeInteger`, and at least 1. The cap is `MAX_SAFE_INTEGER`, not `MAX_QUANTITY`.
   - `percent` values are also at most 100, and must total 100.
   - `amount` values go through `parseAmount`. `"0.00"` is allowed.
   - Unknown fields are ignored, inside parts too.

3. **Store (`src/store.ts`).** Register `line-split` as a write command. In one transaction:
   1. `requireRow(db, "lines", id, "line", "FOR UPDATE")`, the same lock `assignLine` takes.
   2. Check each party in order with `requireRow` and `PARTIES[kind].table`. Unknown, malformed or wrong-kind ids are `not_found`. No bulk `ANY(...)` query.
   3. Check the `quantity` or `amount` sum against the locked line (`invalid_input`).
   4. Only then delete the old shares and insert the new ones.

   Throw on any failure; never catch and commit. Insert sequentially in part order (no `Promise.all`), since `loadLines` orders by `shares.id`. Keep `0.00` shares.

4. **No migration.** Store only the resulting cents in `shares`, not `by` or the values. A later ticket can add them if it needs them.

5. **Output and existing commands.** Return the line alone, in the existing line shape. `line-assign`, `loadLines` and `totals` should already handle multiple shares. Verify this with tests before changing them.

6. **Tests.** In `test/commands.test.ts`, add these after the existing assertions, with their own purchases and preferably an unused currency:
   - The five ticket examples.
   - `"0.02"` by `share` 1, 1, 98 gives `"0.01"`, `"0.00"`, `"0.01"`.
   - A `"999999999999.99"` line with values near `MAX_SAFE_INTEGER`, asserting exact cents.
   - A failed split leaves an earlier split unchanged.
   - `line-assign` after a split, with and without a target.
   - Repeating a split leaves one set of shares.
   - Order through `purchase-get` and `purchase-list`.
   - `totals` still adds up.
   - Parallel `line-split` and `line-assign` processes using async `spawn` (the existing helper is synchronous). The final shares must match exactly one command's result.

7. **Finish.** `npm test` and `npx tsc --noEmit` both pass. `npx tsx` doesn't work here (see `TOOLBOX.md`).

## Easy to get wrong

- Converting to `Number` anywhere in the arithmetic.
- Error order: input shape and percent total, then line, then parties, then line-dependent sums.
- Deleting old shares before every check has passed.
- Rejecting `2.0` (it parses to 2 and is valid), or accepting `"2"`, `1.5` or `1e300`.
- Echoing input values or database text in error messages.
