- **One money module owns the rule.** A single table (`JPY`, `KRW` → 0; `KWD`, `BHD` → 3; otherwise 2) sits behind `decimalsOf(currency)`, and parsing, formatting, limits, the rounding step and `currency-info` all derive from it. Moving a currency between 0, 2 and 3 decimals, or adding one, must be a one-line edit with no data migration; no `100n`, `.00` or `{2}` may remain elsewhere.

- **Store every amount in one fixed scale, thousandths, whatever the currency.** The currency then affects only what is accepted, printed and handed out as leftovers, so the table can change without reinterpreting stored rows. Do not store per-currency minor units.

- **Migration `008` multiplies every stored money value by 10 exactly once.** That covers `lines.cents`, `shares.cents`, `returns.cents`, `return_splits.cents` and `leftover_cents`, and split part `value` only where the method is `amount` (share, percent and quantity values are not money). Rename the columns and `bigint` fields from `cents` to `units`, so that missed code is visible, and update `postgres-checks.ts`, `memory.ts` and `memory-backup.ts` to match.

- **Old fractional amounts must survive.** `"12.50"` could be stored in `JPY` before now, so migration must neither round nor refuse it. The formatter prints the currency's decimals, and adds further digits only when a stored value cannot be shown exactly, which new input can never create; record this exception in an ADR that supersedes 0002.

- **Make currency a required argument of `parseAmount` and `formatAmount`, with no default.** Carry it to where lines are handled (for example on `StoredLine`), since `showLine`, returns and splits by amount have none today. Update `gift-reports`, `totals`, `search` counts and `purchaseTotal` callers the same way.

- **`allocate` takes the currency's step (1000, 10 or 1 thousandths).** Proportional parts round down to a multiple of the step, leftovers go out one step at a time, and any sub-step remainder from an old amount goes to the next part with room, so sums stay exact. Splits by share, percent and quantity, and both first placement and re-placement of returns, all pass it; `USD` results must be identical to today's.

- **Check amounts against the currency in one place, even when the currency is only known after a lookup.** For `return-add` and `split` by amount, first reject anything that is not a string of the form digits with 0 or 3 or 2 decimals, then, after `not_found` is settled, require the line currency's exact count (`invalid_input`). A missing line with a malformed amount thus stays `invalid_input`, as now.

- **Receipt readers use the same parser with the header's currency.** `columns.ts` parses items and `TOTAL` itself, so it must validate the currency first and then both, while `plain` relies on `checkPurchase`. A receipt already waiting is judged by the new rules on retry.

- **Limits are defined once, in whole units.** A line allows up to 999999999 plus the currency's full decimals (`999999999`, `999999999.99`, `999999999.999`), and the total and restore-check bounds are derived from that.

- **`min_total` and `max_total` have their own currency-free parser.** It accepts exactly 0, 2 or 3 decimals (not 1), converts to thousandths, and compares directly with stored totals.

- **Backups hold the stored thousandths and follow the existing version rule.** A backup taken before `008` is refused because the migration list differs, as for earlier migrations; do not add a converter.

- **Tests pin the seams likely to change.** Use a table-driven test over 0, 2 and 3 decimals for parse, format and allocate, plus an upgrade test from `007` with `USD`, `JPY` (including a fractional one), `KWD`, a return and a split by amount.