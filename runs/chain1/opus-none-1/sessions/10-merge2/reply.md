t6, t7 and t8 are merged into main and committed. The type check is clean and all 77 tests pass, three of them new tests that use the merged features together.

Some features didn't know about each other, so I joined them up:
- **Gifts and undo:** the gift lists now leave out undone purchases and ignore undone returns. A redo brings them back as they were.
- **Backup and waiting receipts:** a backup now includes receipts that are waiting for a reader, with their content. `restore` therefore refuses a database that holds only a waiting receipt.
- **Database upgrade steps:** each branch had added its own step number 4. They now run in the order t6, t7, t8, after the steps already on main.
- **File reading:** t7 and t8 had each changed this code, so it is now shared in `src/files.ts`.

I also ran the real `./bin/engine` on data from older versions. A database filled by the old main upgrades with nothing lost, and a backup written by t7 alone restores correctly.

**Databases made by a single branch:** one that was migrated by t6, t7 or t8 on its own can't be upgraded and has to be made anew. I assumed that's fine because none of the branches was released. This and the choices on gifts and backups are in `QUESTIONS.md`.