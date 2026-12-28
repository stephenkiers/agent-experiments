The ticket is done. Branches t6, t7 and t8 are merged into `main`, and the working tree is clean.

**Result**
- Typecheck passes (`tsc --noEmit`).
- All 103 tests pass, including the Postgres-backed ones.
- `./bin/engine migrate` prints `{"ok":true}` and is idempotent. Smoke tests of `unknown_command`, `undo-list`, `receipt-waiting`, `reader-list` and `gift-year` behave per the contract.

**Commits (on `main`)**
- `4771603` Merge t6 (gifts)
- `66b6d47` Merge t7 (undo, redo, backup, restore)
- `820eae0` Merge t8 (readers, waiting receipts)

**Decisions I made (also in `QUESTIONS.md`)**
- **Migration names clashed.** t6, t7 and t8 each added a `0005-*.sql`. Migrations are applied by file name (ADR 0004), so I kept t6's `0005-gifts.sql` and renumbered the others:
  - t7 → `0006-undo-and-backup.sql`
  - t8 → `0007-readers-and-waiting-receipts.sql`
- **ADR numbers clashed too.** t6 and t8 both used 0019, and t7 used 0020. I renumbered t7's ADRs to 0020 and 0021, and t8's to 0022, and updated the code comments that cite them. This is safe only because none of these migrations had been applied to a shared database. Please confirm this numbering.
- **Conflicts** were all "keep both" (gift and undo methods, `undone` and `reader` fields, command entries). Nothing was dropped.

**Blocked:** one `grep` on `src/core/gifts.ts` was denied by the permission system. I read the same code with the search tool instead, so nothing was lost.