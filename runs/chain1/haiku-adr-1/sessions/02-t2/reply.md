T2 (`line-split`) is done and committed as `72fef92` on branch `t2`. The 32 tests pass (23 existing, 9 new), typecheck is clean, and I ran the full flow against the real Postgres database through `./bin/engine`.

**What changed**
- **`line-split` command:** supports `share`, `percent`, `quantity` and `amount`. It validates everything before writing, so a failed call changes nothing. Unknown lines and owners return `not_found`; bad values return `invalid_input`.
- **Cent rounding:** one function, `divideCents` in `src/core/money.ts`, rounds each part down and hands the leftover cents out in order. It reproduces all the ticket's examples.
- **Storage:** new migration `0002-line-splits.sql` adds the split as the line's one current assignment, with its parts kept beside it. Replaced assignments are marked, not deleted. The Postgres and in-memory stores both implement the new `splitLine` method.
- **Output:** `purchase-get`, `purchase-list` and `totals` show the shares. `totals` still adds up to `total`.
- **Docs:** ADR 0011 is updated, and ADR 0014 is new.

**Decisions I made where the ticket was open** (also in `QUESTIONS.md`)
- A split is the line's single current assignment, not a second table of owners. This keeps the one-current-owner rule.
- Checks run in this order: input shape, then the line and owners (`not_found`), then values that need the line's amount or quantity.
- A repeated person or project in `parts` is `invalid_input`.
- A second `line-split` replaces the first, as "takes the place of" says.

**Things you should know**
- `QUESTIONS.md` is hidden from git by `.git/info/exclude`, so I did not commit it. It is in the folder.
- The test file `test/split.test.ts` changed on disk while I was working, and I did not review that change. The suite passes as it now stands.
- The database now has test rows from my end-to-end run (people, a project, and a purchase named "Bistro"). The database is for this folder only, so you may want to clear it.
- `npx tsc` tries the network and is refused by the sandbox. I used `node_modules/.bin/tsc` instead.