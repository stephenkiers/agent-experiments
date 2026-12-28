I added `line-note` and `statement`, and committed them as `e4f634b`. The type check passes and all 93 tests pass, including the new ones in `test/statement.test.ts`.

**What works now**
- `line-note` sets, replaces or removes a note, and every line now prints `"note"`.
- `statement` lists a person's shares for a month and currency, less returns, plus the gifts given to them. It takes returns off split lines with the same code `totals` uses, so the two agree.
- Run `./bin/engine migrate` once on an existing database to add the note column.

**Two older bugs I fixed along the way**
- **Gift reports:** `gift-year` and `gift-person` were still counting undone purchases and undone returns. The statement has to leave those out and follow `gift-year`'s rules, so their output changes wherever something has been undone.
- **Backups:** `backup` was dropping gift marks, which reader a purchase came through, and receipts waiting to be read. It now keeps all of these, plus notes. Older backup files still restore, but they never held that data, so make a new backup.

**One thing to check:** I read "Gifts are not items" to mean the `gifts` figures add no items. A line marked as a gift still appears in the items of anyone who has a share in it. If you meant gift lines to be left off, that's a small change.

That question and the other decisions are in `QUESTIONS.md`. It's in the folder but not in the commit, because `.git/info/exclude` tells git to ignore it.