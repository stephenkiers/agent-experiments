I merged t2, t3 and t4 into `main` and committed the result. The type check is clean and all 32 tests pass, including the ones that run against Postgres.

**What needed fixing beyond the text conflicts:**
- **Migrations:** t2 and t3 both added a migration numbered `0002`. I renamed t3's to `0003_returns_and_duplicates.sql`. If any database outside this folder has already run t3's branch, it would try to apply that file again under the new name and fail.
- **Decision records:** three were numbered `0014`. They now run from `0014` to `0017`.
- **Leftover cents:** splits and returns each had their own rule, but `docs/adr/0002` says there should be one place. Both now use `divide` in `src/core/money.ts`.
- **A t2 test:** it expected a split line without the `returned` field that t3 adds, so I updated the expected output.
- **Purchase totals:** duplicate detection, search and the printed output now share one `purchaseTotal` function.

I also added `tests/together.test.ts`, which covers returns on a split line and search after a duplicate has been removed.

**One choice for you to check:** search filters (`min_total`, `max_total`) and `purchase-count` use the amount originally bought, while the `totals` command subtracts returns. Neither branch said how these should meet, so I left both as they were and noted it in `QUESTIONS.md`.

The tests here ran on Node 22.22.2, not the Node 24 that `TOOLBOX.md` mentions. The sandbox also blocked an attempt to reach `registry.npmjs.org` during the test and type-check commands, and they passed without it.