`rule-apply {"force":true}` now also takes lines that are already for somebody. Each line a rule fits goes wholly to the earliest-added fitting rule, with that rule as its reason. Without `force`, it behaves as before. The type check is clean, all 68 tests pass (including the Postgres ones), and the work is committed as `2699628`.

**How `force` behaves**
- It overrides choices made by hand, including split lines.
- A line no rule fits keeps what it has.
- Gift marks and returns stay on their lines.
- The replaced shares are kept in the database, as with any other reassignment.
- A `force` value that isn't `true` or `false` gives `invalid_input`.

**Decisions to check** (both are in `QUESTIONS.md`)
- **Counting:** `assigned` counts every line a rule fits, even one that rule had already assigned, so running the command twice reports the same number. If you want only lines that actually changed, it's a one-line move in `src/core/rules.ts`.
- **Undone purchases:** `force` leaves their lines alone, so `redo` brings them back as they were.

I updated decision records 0006 and 0018, because both said or implied that rules never override a person.

`QUESTIONS.md` is **not in the commit**: `.git/info/exclude` lists it, and I left that as it was. If you want it tracked, run `git add -f QUESTIONS.md`.

The sandbox blocked a connection from `npx` or `npm` to `registry.npmjs.org`. It didn't affect the type check or the tests.