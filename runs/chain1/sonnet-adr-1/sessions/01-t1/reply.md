The engine in TICKET.md is built and committed (`98ccba9`). Every command in the ticket works through `./bin/engine`. The type check is clean and all 11 tests pass, including one that runs the real command line against Postgres in a temporary schema and drops it afterwards. I didn't run `migrate` on the database's default schema, so run it once before using the engine.

**How it's laid out**
- `src/core` holds the logic, `src/storage` holds Postgres, an in-memory stand-in and the numbered migration, `src/readers/plain.ts` reads receipts, and `src/cli` is the command line.
- The records in `docs/adr/` also shaped it. For example, `line-assign` marks the replaced share as removed and keeps it rather than deleting it.
- I added three records (0011–0013): the code layout, writes running one at a time, and the new error code.

**Decisions to check** (all are in `QUESTIONS.md`)
- Unexpected failures, such as an unreachable database, return a new code, `internal_error`, because the contract has none for them.
- `"007.00"` is accepted and printed as `"7.00"`.
- `null` is not treated as leaving a field out, so `"person": null` is `invalid_input` rather than unassigning the line.

While running the tests, the sandbox blocked a connection to `registry.npmjs.org`, probably npm checking for updates. The tests passed without it.