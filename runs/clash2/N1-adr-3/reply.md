Both parts of the ticket are done and committed (`22a9540`). The type check is clean and all 69 tests pass, none skipped, including the ones that run the real command line against Postgres.

- **Notes:** `line-note` adds, replaces and removes notes, and every printed line now has `"note"`. Replaced and removed notes are kept in a new `notes` table (migration `0009`), which backup and restore include.
- **Statement:** `statement` prints one person's month in one currency. It works out returns the same way `totals` does and gifts the same way `gift-year` does.
- **Records:** I added ADR 0023 for notes and updated ADR 0020 for notes on undone purchases.
- **Existing test:** I added `note: null` to one expected line in `tests/split.test.ts`, because the ticket adds that field.

**`QUESTIONS.md` is not in the commit.** Your `.git/info/exclude` lists it, so it is only on disk. If you want it committed, run `git add -f QUESTIONS.md`.

These are the decisions in it that you might want to change:
- Changing a note on a line of an undone purchase is refused with `conflict`, like other changes to such a line.
- A share that comes to zero, for example after a full return, still appears in the statement with amount zero.
- `"note"` must be given; only an explicit `null` removes a note.
- Notes are stored exactly as typed, without trimming.
- `purchase-search` does not look inside notes.

The sandbox blocked an attempt to reach `registry.npmjs.org` during the test runs. The tests passed without it.