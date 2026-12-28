I added the `line-split` command as TICKET.md describes and committed it as `78819eb`. The type check and all 27 tests pass, including the ticket's five examples on both the in-memory and Postgres stores.

**What changed**
- **Splitting:** all four methods (`share`, `percent`, `quantity`, `amount`) work, with leftover cents handed out in the order the parts were given. A split replaces the earlier assignment, and `line-assign` replaces a split.
- **History:** each split records its method, values and order, and which parts got an extra cent. Replaced shares are kept, marked as retired.
- **Database:** a new migration, `002_line_splits.sql`, adds what splits need. A test confirms that upgrading a database with existing assignments leaves them unchanged. **Run `./bin/engine migrate` after upgrading, before any other command.**
- **Docs:** I updated the README and the decision record about line shares (`docs/adr/0011`).

**Decisions the ticket left open** (also in `QUESTIONS.md`)
- A split can have at most 1,000 parts, and a `share` value can be at most 1,000,000. Anything larger is `invalid_input`.
- With `by: "amount"`, a part may be `"0.00"`.
- Repeating the same split prints the line and records nothing new. Changing the order or method counts as a new choice.