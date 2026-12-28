t6, t7 and t8 are merged into `main`, one merge commit each, and everything is committed. The type check and all 115 tests pass, both in memory and against Postgres.

**What I changed beyond resolving conflicts**
- **Numbering:** all three branches used migration 0005 and decision record 0018. As in earlier merges, I renumbered:

| Feature | Migration | Decision record |
|---|---|---|
| Gifts (t6) | 0005 | 0018 |
| Undo (t7) | 0006 | 0019 |
| Backup (t7) | none | 0020 |
| Readers and waiting receipts (t8) | 0007 | 0021 |

- **Backups:** t7's backup would have left out gifts, each purchase's reader and waiting receipts. They are now included, so the backup format is version 2. Version 1 files still restore.
- **Gifts on undone purchases:** marking or unmarking a gift on a line of an undone purchase is now a `conflict`, the same as assigning, splitting or returning that line.

I added tests that use the merged features together. I also ran two upgrade checks with the old code: a database made by the previous `main` migrated cleanly, and a backup written by the t7 branch restored correctly.

**What you should know**
- **Branch databases:** a database that was itself migrated by the t7 or t8 branch can't be migrated further, because of the renumbering. For a t7 one, back it up with t7 and restore it here. Databases made by `main` or t6 are fine.
- **`QUESTIONS.md`:** it holds my decisions on the points the ticket left open. It is in the folder but not committed, because this repository's `.git/info/exclude` ignores it; I left that setting alone.
- **Leftover files:** my command to delete the scratch files was blocked because it needed approval. They are in the sandbox's temporary folder, outside the repository, and can be deleted.