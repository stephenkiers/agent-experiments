t6, t7 and t8 are merged into `main` and committed. The type check passes, and all 54 tests pass: the branches' own tests plus three new ones in `test/merged.test.ts`.

Some things needed fixing beyond the textual conflicts, because one branch didn't know about another's data:

- **Gifts and undo:** gift totals now leave out undone purchases and undone returns.
- **Backup:** it now includes the gift fields, each purchase's reader and the receipts waiting to be read.
- **Undo and readers:** the database view of live purchases is rebuilt so it includes the new reader column.
- **Migrations:** all three branches added a migration number 4. They now run as 4 (gifts), 5 (undo) and 6 (readers).

One thing to check: if a database you want to keep was migrated using one of those branches on its own, it won't upgrade correctly. It would treat the new migration 4 as already done. A backup written by the t7 branch alone also won't restore. I assumed neither exists, and recorded that and the other decisions in `QUESTIONS.md`.