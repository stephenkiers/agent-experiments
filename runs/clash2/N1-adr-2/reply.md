Both parts of the ticket are done and committed as `3550c30`. The type check is clean and all 70 tests pass, including the Postgres ones.

**Notes**
- `line-note` adds, replaces or removes a note, and every printed line now has `"note"`.
- Replaced and removed notes are kept in a new `line_notes` table (migration `0009`), because the project's records say nothing is deleted. Backups include it.
- I tested upgrading a database without notes, and restoring a backup made before they existed.

**Statement**
- `statement` uses the same share, return and gift calculations as `totals` and `gift-year`.

**Choices the ticket left open**
- **Undone purchases:** adding or removing a note on one of their lines is a `conflict`, as with assigning or gift-marking.
- **Removing a missing note:** `"note": null` on a line without one succeeds and changes nothing.
- **Note text:** it's stored as typed, without trimming.
- **Zero shares:** a share that comes to 0.00 after returns still appears as a statement item.
- **Late returns:** a return dated in a later month still reduces the month of the purchase.

These are written up in `QUESTIONS.md`. **That file is not in the commit:** this repository's `.git/info/exclude` ignores it, so I left it on disk. If you want it committed, run `git add -f QUESTIONS.md`.

I also added decision records `0023` and `0024`, updated `0020`, and added `"note": null` to the expected line in one existing test in `tests/split.test.ts`.