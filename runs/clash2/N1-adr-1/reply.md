Both features are built and committed (`f112008`). The type check is clean and all 70 tests pass, including the Postgres ones. I also ran `line-note` and `statement` through `./bin/engine` against a temporary schema, which I dropped afterwards.

**What changed**
- **Notes:** `line-note` adds, replaces or removes a note, and every line now shows `note`. Replaced and removed notes are kept in a new table (migration `0009_line_notes.sql`), which backups include.
- **Statement:** `statement` uses the same share and return arithmetic as `totals`, and the same gift rules as `gift-year`.
- **Existing test:** I added `note: null` to one expected line in `tests/split.test.ts`, because it lists every field of a line.
- **Decision records:** I added ADR 0023 for notes and statements, and updated ADR 0020 to cover notes on undone purchases.

**Choices the ticket left open**
- `line-note` on a line of an undone purchase is a `conflict`, like other changes to such a line.
- `"note":null` on a line with no note succeeds.
- Leaving `note` out altogether is `invalid_input`, so a note can't be removed by accident.
- Notes are stored exactly as written, including surrounding spaces.
- A share that is zero, or fully returned, still appears on the statement with a zero amount.

**`QUESTIONS.md` is not in the commit.** I wrote those choices there, but this repository's `.git/info/exclude` lists it, so git ignores it. I left that setting alone, and the file is in the folder. If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add open questions"`.