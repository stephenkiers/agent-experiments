I've built the returns and duplicates work from TICKET.md and committed it on `t3` as `9bd4dde`. The full suite passes (22 of 22) and the typecheck is clean.

**What changed**
- **Returns:** `return-add` records a return on a line. Zero or negative amounts give `invalid_input`, and a return that would take a line past its amount gives `conflict`. The lock on the line stops two concurrent returns from both passing that check. Lines and purchases now carry `returned`, and `totals` subtracts returns.
- **Duplicates:** every purchase gets `duplicate_of`, set to the earliest matching purchase. Merchants match ignoring case and spaces at either end. `duplicate-list` shows open cases in the order added. `duplicate-resolve` with `keep: true` clears the case, and with `keep: false` removes the purchase along with its lines and returns.
- **Upgrades:** `migrate` adds the `returns` table and the `duplicate_of` column in place. Running it twice changes nothing.
- **Tests:** I added `tests/returns-duplicates.test.ts` and extended `tests/totals.test.ts`.

**Decisions I made (also in QUESTIONS.md)**
- Removing a mistaken duplicate is a hard delete, not a flag. Only a copy can be removed, and a copy is never the earliest purchase, so nothing points at a removed row.
- Each line has at most one owner, so a return comes off that owner in full. The ticket's proportional split across several shares isn't built, because no command can yet give a line several owners.
- I changed one existing test. The "changes nothing" CLI test counted every purchase in the database, which broke when my new test file ran in parallel. It now counts only its own currency.

**Things to know**
- QUESTIONS.md is written, but `.git/info/exclude` lists it, so it's not committed. It sits in the folder.
- `npm test` and `npm run typecheck` each trigger a sandbox network warning for `registry.npmjs.org`. Both still succeed, and I ran the local `node_modules/.bin/tsc` to typecheck.