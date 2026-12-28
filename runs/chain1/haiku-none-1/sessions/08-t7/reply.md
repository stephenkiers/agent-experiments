T7 is done and committed as `2975ac3` on branch `t7`. All 60 tests pass (51 existing, 9 new in `test/undo.test.ts`) and the typecheck is clean.

**What's in place**
- **Undo and redo:** `undo` and `redo` take exactly one of `purchase`, `return` or `rule`, with an optional `why` on undo. Undone things are kept in a new `undone_items` table, so redo removes the row and restores them exactly.
- **Effects of undo:** an undone purchase leaves `purchase-list`, `purchase-search`, the counts and totals, `rule-apply`, `rule-suggest` and duplicate detection. An undone return stops counting and frees its amount. An undone rule stops assigning, and lines it assigned earlier keep their reason.
- **Listing:** `undo-list` prints undone things in the order they were undone. `purchase-list` takes `include_undone`, and every purchase now carries `"undone"`.
- **Backup and restore:** `backup` writes every stored table, including `seq` values and undone rows, to one JSON file. `restore` fills an empty migrated database from it. A test restores into a second schema and compares the output of the main commands, ids and order included.

**Decisions I made where the ticket was open** (also in `QUESTIONS.md`)
- Redo of a return that would take its line over the line amount is `conflict`. The ticket didn't say this, but it's the only way to keep the stored state valid.
- On restore into a non-empty database, the `conflict` check runs before the file is parsed.
- Other commands (`line-assign`, `line-split`, `return-add`, `duplicate-resolve`) still work on undone things. Their effects only count once the thing is redone.
- `duplicate-list` leaves out undone purchases.

**A fix outside the ticket:** removing a duplicate case (`duplicate-resolve` with `keep: false`) failed on split lines because it didn't delete their `line_shares`. It now does.

**Things to know**
- `QUESTIONS.md` is written but not committed. It matches an ignore rule via `.git/info/exclude`, and I didn't force-add it. If you want it in the repo, that exclude line needs changing.
- `npm test` prints a sandbox notice about a blocked connection to the npm registry. It doesn't affect the results.