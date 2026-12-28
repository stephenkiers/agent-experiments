Returns and duplicate detection are both in, and committed as `087efd9`. The type check passes, and all 19 tests pass, including the ones that run the real command line against Postgres.

**What was added**
- **Returns:** there's a new `return-add` command, lines and purchases now show `returned`, and `totals` counts only what's left after returns.
- **Duplicates:** purchases, including ones read from receipts, now carry `duplicate_of`, and there are new `duplicate-list` and `duplicate-resolve` commands. A purchase you reject is marked as removed, not deleted.
- **Database and records:** migration `0002` adds the storage, and ADRs 0014 and 0015 record the decisions.

**Choices worth checking** (these and a few smaller ones are in `QUESTIONS.md`)
- **Existing purchases:** the migration also flags copies already in the database, so they'll show up in `duplicate-list` after you run `migrate`.
- **Removed purchases:** `purchase-get`, `line-assign` and `return-add` answer `not_found` for them. `duplicate-resolve` answers `conflict`.
- **Splitting returns:** with several shares and several returns, the ticket's leftover-cent rule could push a share below zero. In that case the cent goes to the next share instead. No command can create a multi-share line yet, so this split is only tested directly, not through the command line.

The sandbox blocked one connection to `registry.npmjs.org` while I ran the checks, probably `npm` or `npx` looking for updates. Nothing depended on it.