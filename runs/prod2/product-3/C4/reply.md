I added `paid_by` to purchases but did **not** build `owes` or `settle`, so C4 is only partly done.

**Why they're left out:** `docs/product/0006-portions-not-debts.md` says "Who owes whom, paying back and settling up are not part of it." The ticket says it can't overrule a record there. Both commands answer `unknown_command`, and P6 is unchanged.

**What works now:**
- `purchase-add` accepts an optional `paid_by`, and every printed purchase includes it (`null` if none was given).
- An unknown person gives `not_found`, and nothing is stored.
- It's kept in Postgres through a new migration (`0012_paid_by.sql`), and survives backup and restore.
- I recorded the decision in `docs/adr/0025-who-paid-is-only-kept.md`.

The type check passes and all 90 tests pass, including the Postgres ones. It's committed as `fa696b8`.

**For you to decide** (all in `QUESTIONS.md`):
- **`owes` and `settle`:** either drop them from the ticket, or change P6 and ask for them again.
- **`paid_by`:** I read P6 as allowing it, since noting who paid isn't working out debts. If you meant to rule that out too, it should be removed.
- **Changing the payer:** no command can set or change it after a purchase is added, and purchases read from receipts have no payer.

`QUESTIONS.md` is in the folder but **not in the commit**, because a git ignore rule outside the repository's `.gitignore` excludes it. If you want it tracked, run `git add -f QUESTIONS.md && git commit -m "C4 questions"`.