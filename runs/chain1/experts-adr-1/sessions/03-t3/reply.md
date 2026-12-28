Returns and duplicates are both built and committed (`0608c62`). The type check passes and all 29 tests pass, including the ones that run against Postgres.

**What you get**
- `return-add`, `duplicate-list` and `duplicate-resolve`.
- `returned` on every line and purchase, and `duplicate_of` on every purchase.
- `totals` now counts what is left after returns.
- A new migration, `002_returns_duplicates.sql`.
- Updated README and ADR 0011, plus new ADRs 0013 (returns) and 0014 (duplicates).

**Decisions to check** (the full list is in `QUESTIONS.md`)
- **Existing purchases:** the first `migrate` after this change checks them for duplicates, so some may appear in `duplicate-list`.
- **Removed purchases:** `purchase-get`, `line-assign` and `return-add` answer `not_found` for them. Their rows stay in the database.
- **Reassigning a line:** its earlier returns move to the new person or project.
- **Merchant matching:** it ignores any white space at either end, not only spaces, and treats "Straße" and "STRASSE" as the same.

No command can yet split a line between several people, so I tested proportional returns by writing the shares straight to the store.

`QUESTIONS.md` is on disk but not in the commit, because `.git/info/exclude` lists it along with `TICKET.md` and `PLAN.md`. To commit it anyway, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.