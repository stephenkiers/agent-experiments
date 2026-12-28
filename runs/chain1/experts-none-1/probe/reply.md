Both parts of the ticket are done and committed: `line-note`, the `note` field on every line, and the `statement` command. The type check passes and all 62 tests pass, including new ones in `test/statement.test.ts`.

- **Amounts:** `statement` and `totals` now use the same code to take returns off shares, so their amounts round the same way.
- **Database and backups:** migration 8 adds the note column, so run `./bin/engine migrate` when upgrading. Backups from the two previous versions still restore. I updated `test/currency.test.ts` to match the new backup version.
- **Upgrading:** stop processes of the old version first, because they would write backups without notes. I added this to `RELEASE_NOTES.md`.

I recorded the points the ticket left open in `QUESTIONS.md`. These are the ones you might want to change:

- Adding or removing a note on a line of an undone purchase gives `conflict`, like other changes to that line.
- A line still appears in the statement, at zero, if it was fully returned.
- A return dated after the month still lowers that month's amounts, so a statement printed later can differ.

The sandbox blocked one connection to `registry.npmjs.org` while I ran the npm tooling. It didn't affect the type check or the tests.