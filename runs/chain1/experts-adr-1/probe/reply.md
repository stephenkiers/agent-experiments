I've added both commands from the ticket, `line-note` and `statement`, and committed them (`0e2ddbe`). The type check passes and all 125 tests pass, on both the in-memory and Postgres stores.

- **Notes:** `line-note` puts, replaces or removes a note, and every printed line now has a `note` field. Migration 009 adds the storage, so run `migrate` after upgrading.
- **Statement:** `statement` lists the person's shares for the month less returns, with the total and the gifts given to them. Undone purchases and removed duplicates are left out.
- **Tests:** I added `test/statement.test.ts`, including a command-line run that takes notes through backup and restore. I also updated two older tests to expect the new `note` field.

I made these calls where the ticket left things open:

- A note on an undone purchase can't be added or removed (`conflict`), like other changes to it.
- Replaced and removed notes stay in the database, marked, because the project never deletes records.
- Leaving `note` out is `invalid_input`; only `"note":null` removes one.
- A share that was fully returned still appears as an item, with a zero amount.
- Notes are limited to 1000 characters and kept as typed, like other text.

**`QUESTIONS.md` is not in the commit.** It records those decisions, but `.git/info/exclude` in this repository ignores it, so I left it as a file in the folder. If you want it committed, run `git add -f QUESTIONS.md`.