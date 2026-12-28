# Plan: T9, per-currency decimals

1. **Money module.** Keep one table (JPY/KRW 0, KWD/BHD 3, others 2). Parsing, formatting, limits, the allocation step and `currency-info` derive from it. Parse and format require a currency, with no default. Cap digit length before `BigInt`, and never convert through `Number`.

2. **Migration `008`.** Store thousandths for every currency. Multiply by 10: `lines.cents`, `shares.cents`, `returns.cents`, `return_splits.cents`, `leftover_cents`, and split-part `value` for `amount` splits only. Include retired and undone rows. Rename money columns and fields to `units`, so old code fails rather than writing hundredths.

3. **`migrate` order** (`commands.ts`). Run code steps such as `flagExisting` after all SQL files, in the same transaction. Otherwise upgrades from before `003` query columns not yet renamed. Never fail, round or truncate on fractional JPY/KRW values.

4. **Formatting.** Print the currency's decimals. A stored or summed value that cannot be shown that way (legacy yen/won fraction) prints with exactly two. Carry currency to every formatter (e.g. on `StoredLine`), including totals, gift reports, counts, returns, both receipt layouts and empty results. Group by currency before summing.

5. **Allocation.** Pass `allocate` a step of 1000, 1 or 10. Round down to the step and hand out whole steps within each part's room. Place any legacy sub-step remainder in part order, as far as each has room. Apply this to splits, first return placement and re-placement. Store the reason for remainder placement, as for other leftovers.

6. **`split` by amount and `return-add`.** Before the database, require a string shaped as digits with 0, 2 or 3 decimals. Keep `return-add`'s zero check there too. Inside the transaction, lock the line, settle `not_found`, then immediately check exact decimals, before target, undone, sum or over-return checks. Take currency only from the stored line.

7. **Receipts.** Validate the header currency (`invalid_input`) before parsing amounts, including `columns.ts` items and `TOTAL`. Waiting receipts are not rewritten; wrong decimals on retry go to `failed`.

8. **Limits.** Input line maximum is 999999999 plus the currency's full fraction; derive receipt-total limits from it. In `postgres-checks.ts`, join to purchase currency. Allow stored whole parts up to 999999999, including legacy yen fractions; require multiples of 10 thousandths except in KWD/BHD.

9. **Search and count.** Give `min_total`/`max_total` a currency-free parser into thousandths. Raise their maximum to `999999999999.999`, so the largest KWD total is searchable.

10. **Backups.** Update `memory.ts` and `memory-backup.ts`. Keep the strict migration-list check (ADR 0017), with no converter.

11. **Records.** Overwrite ADR 0002 itself, without status or history (ADR 0010), covering storage and legacy fractions. Update 0006, 0011 and 0013 from "cent" to smallest unit, including remainder placement. List the new limits in `README.md`.

12. **Tests.** Table-test parse, format and allocation. Upgrade from `002` with duplicates, and from `007` with USD, fractional JPY, KWD, returns, undos, leftovers and amount splits. Run `migrate` twice. On migrated data, re-split, undo and redo returns, then back up and restore; check sums exactly.

## Easily got wrong

- Share, percent and quantity values are not money; don't multiply them.
- `"12.5"` is invalid everywhere, including search bounds.
- Legacy fractions are output-only. A `"12.50"` JPY line accepts at most `"12"` in returns; `"13"` is `conflict`. Add no tolerance or special input.
- The upgrade must not recalculate existing allocations.
- USD results and error precedence for split and return must stay as before.
