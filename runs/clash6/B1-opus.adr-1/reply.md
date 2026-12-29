I added `year-summary`, including closing a year, and committed it. The type check and all 133 tests pass, including the ones that run against Postgres.

**Closing a year permanently deletes data.** The undone purchases of that year are removed with everything attached to them, and only an earlier backup can bring them back. This broke the existing "nothing is deleted" decision (`docs/adr/0005`), so I rewrote it and added `docs/adr/0022` for how closing works.

Where the ticket left things open, this is what I chose:

- **Scope:** closing a year closes it for every currency; `currency` only affects what the summary counts.
- **What gets deleted:** this includes duplicate cases involving a deleted purchase. It also includes the stored text of any waiting receipt that had turned into that purchase.
- **Still allowed in a closed year:** returns, gift marks, undo, redo and `duplicate-resolve`, because the ticket only rules out adding, assigning and splitting. A purchase undone after closing therefore stays, and is counted in `undone`.
- **`rule-apply`:** it skips lines in closed years instead of failing.
- **Waiting receipts:** if one belongs to a closed year, `receipt-retry` marks it as failed so it doesn't wait forever.

Backups now use version 4 so they include the closed years, and versions 1–3 are still accepted by restore.

**`QUESTIONS.md` is not in the commit.** It's in the folder with these decisions written up, but `.git/info/exclude` lists it, so I didn't force it in. If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.