T9 is done and committed as `2fc26de`. All 121 tests pass, and the type check is clean.

**What changed**
- Every amount now has the decimals of its currency: yen and won 0, dinars 3, everything else 2. This applies to purchases, line splits, returns, gifts, totals, search, counts, receipts (both readers) and backups.
- `"100"` yen split three ways gives `34/33/33`; `"1.000"` dinar gives `0.334/0.333/0.333`.
- Wrong-shaped amounts are `invalid_input`, e.g. `"1200.00"` yen, `"1.25"` dinar, `"12.5"` dollar.
- `min_total` and `max_total` accept 0, 2 or 3 decimals and compare as plain numbers.
- New command `currency-info`. It returns `{"currency":"JPY","decimals":0}` and rejects anything that isn't three capital letters.
- Migration `0008` converts stored amounts once: yen and won divided by 100, dinars multiplied by 10. Backups are now format version 2; version 1 files are converted on restore.
- ADR 0002 is rewritten, ADR 0023 is new, and ADR 0021 is updated.

**Checks I ran**
- `npm test` and `tsc --noEmit` pass.
- `./bin/engine migrate` ran on the folder's database, and 0001 to 0008 applied.
- I ran migration 0008 on pre-change rows in a scratch schema, then dropped it. Yen, dinar and dollar values, returns and split parts all converted correctly. A yen amount that isn't whole yen stops the migration.
- I ran the CLI end to end: purchases, splits, returns, totals, counts, search, backup and both readers.

**Choices I made (details in QUESTIONS.md)**
- A yen or won amount that isn't a whole number of yen cannot keep its value at zero decimals. The migration refuses it rather than rounding. Someone needs to decide those cases.
- The column names stay `amount_cents`, though they now hold the smallest unit.
- `return-add` now looks up the line before checking the amount, because the amount's decimals depend on the line's currency. A bad amount on a missing line is now `not_found`.
- Gift totals were sorted as text, so `"100.00"` came before `"99.00"`. I changed the sort to numeric. This is a bug fix and can change USD output in that case.
- One existing search test expected `min_total: "1"` to be refused. The ticket now allows it, so I changed the test's bad example to `"1.0"`.

**Left for you**
- QUESTIONS.md is in the folder, but `.git/info/exclude` lists it, so I did not commit it. Remove that exclusion if you want it tracked.
- Running `npm test` triggers a sandbox note about a blocked registry request. The tests still pass.