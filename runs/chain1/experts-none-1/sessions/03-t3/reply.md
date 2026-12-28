T3 is built and committed as `8656206` on branch `t3`. The type check passes and all 19 tests pass, including the ones for commands run at the same moment and for upgrading a database made before this ticket.

- **Returns:** `return-add` is in. Lines and purchases now show `returned`, and `totals` takes returns off, splitting each one over the line's current shares.
- **Duplicates:** new purchases, including receipts, now get `duplicate_of`, and `duplicate-list` and `duplicate-resolve` work. A purchase resolved with `keep: false` stays in the database, marked as removed.
- **Upgrade:** `migrate` also flags duplicates that were already stored, as open cases.

I wrote the decisions the ticket left open to `QUESTIONS.md`. **That file is not in the commit:** `.git/info/exclude` ignores it, along with `PLAN.md` and `TICKET.md`, and I left that setting alone. If you want it committed, run `git add -f QUESTIONS.md`.

These are the decisions most worth checking:
- Old duplicates being flagged by `migrate`.
- Only ordinary spaces being ignored at the ends of a merchant name, not tabs.
- A removed purchase answering `not_found` to `purchase-get`, but `conflict` to `duplicate-resolve`.

During the test run the sandbox blocked a connection to `registry.npmjs.org`. The tests passed without it.