t2, t3 and t4 are merged into `main`, and the work is committed. The typecheck is clean and all 41 tests pass against the database, none skipped.

Two things came up along the way:

- **Conflicts.** t2 and t3 both changed the schema in `src/db.ts`, the `totals` query in `src/engine.ts`, and the command table. I kept both sides in each case. In the test file I restored a closing `});` that the merge had dropped from the t2 test block.
- **Returns on split lines.** The ticket doesn't say what a return on a split line should reduce. I chose to take it off the parts in order, first part first, so the per-person and per-project totals still add up to the currency total. A 10.00 line split 5/5 with a 3.00 return shows 2.00 and 5.00. I checked this through the CLI. The reasoning is in `QUESTIONS.md`, along with the note that `totals` is where to change it if you'd rather have the return split in proportion.

`QUESTIONS.md` is ignored by a global git config on this machine, so I force-added it to commit it. You may want to remove that ignore rule.

Commits on `main`: `3d5f327` (merge t3), `5dd164c` (merge t4), `4cb055f` (QUESTIONS.md). The t2 merge was a fast-forward.