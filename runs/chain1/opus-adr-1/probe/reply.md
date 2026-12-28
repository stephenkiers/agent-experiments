Both features in `TICKET.md` are built and committed as `654ac5d`: `line-note` and `statement`. The type check and all 132 tests pass, including the Postgres ones. I also ran both commands through `./bin/engine` against a temporary schema.

**What changed**
- **Notes:** every printed line now has `"note"`. A note that is replaced or removed is kept with when and why, because the design records say nothing is deleted. This needed a new migration, `0009-line-notes.sql`.
- **Statement:** it uses the same share-after-returns calculation as `totals`, and the same gift counting as `gift-year`.
- **Backups:** they now include notes, so the backup version went from 3 to 4. Versions 1–3 still restore.
- **Existing tests and records:** I updated the tests for the new field and version, and the design records in `docs/adr`, adding `0022`.

**One decision for you to check:** if a line is a gift to Ana and Ana also has a share on it, is it an item on Ana's statement? The ticket says every line with a share is an item, but also that "gifts are not items". I kept it as an item and also counted it under `gifts`, so the statement total agrees with `totals`. If it should be left out of the items, that's a one-line change in `src/core/statement.ts`.

I made two smaller calls:
- Adding or removing a note on a line of an undone purchase fails with `conflict`, like other changes to such lines.
- Removing a note that isn't there succeeds.

All three are written up in `QUESTIONS.md`. That file is **not in the commit**, because this repository's `.git/info/exclude` lists it, and I didn't override that.