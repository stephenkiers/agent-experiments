T1 is done and committed as `f056f72`. `npm test` exits 0 with all 17 tests passing, including the CLI tests against the real database.

**What's in place**
- `./bin/engine` runs every command in the contract: `migrate`, `person-add`/`person-list`, `project-add`/`project-list`, `purchase-add`/`purchase-get`/`purchase-list`, `line-assign`, `totals`, and `receipt-read` with the `plain` reader.
- I ran the ticket's Corner Market example end to end. It printed the expected shapes and totals, and the error cases gave the right codes and exit codes.
- Amounts are stored as cents and printed with two decimals.
- Each run is a separate process, and all state lives in Postgres.

**Things to know**
- **QUESTIONS.md is on disk but not committed.** A gitignore rule covers it, so I did not force-add it. Run `git add -f QUESTIONS.md` if you want it in the repo.
- **Node is v22 here**, not the 24 that TOOLBOX.md states. Everything runs on v22.
- **Tests write to the shared database.** Each `npm test` run adds rows and never deletes them. The CLI tests use a random three-letter currency so their totals don't mix with other data.
- **`npx` is unusable here** because it tries the network. I used `./node_modules/.bin/tsc` directly for typechecking.

**Decisions I made where the ticket was open** (all listed in QUESTIONS.md):
- Amounts with leading zeros such as `"007.00"` are rejected.
- `"for": null` and `"for": {}` are rejected. Leaving `for` out gives a line for nobody.
- `"person": null` in `line-assign` counts as "not given".
- "Not a space" means `trim()` is non-empty, so tabs and newlines also count as spaces.
- Names are not unique, and any three capital letters are accepted as a currency.
- Calling any command before `migrate` returns an `internal` error. The ticket asks the caller to run `migrate` first, and I did not enforce that.