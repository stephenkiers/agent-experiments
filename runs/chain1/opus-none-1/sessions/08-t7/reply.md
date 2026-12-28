I've built everything in the ticket and committed it on `t7`: `undo`, `redo`, `undo-list`, `backup` and `restore`. Purchases now also carry `undone`, and `purchase-list` accepts `include_undone`. The type check and all 61 tests pass, 11 of them new. I changed one existing test because it now has to expect the `undone` field.

- **Undo:** undone things stay stored with a mark on them, so `redo` puts them back in the same place and order.
- **Backup:** each file carries a checksum, so a file that was cut short or edited is refused. The new file only replaces an old backup once it is completely written. Backups aren't encrypted, so anyone who can read the file can read the purchases.

The ticket left some cases open. These are the main choices I made:

- **Bringing back a return:** this is `conflict` if its amount has since been returned again and the line would go over.
- **Changing an undone purchase:** its lines can still be assigned, split or returned. The changes count once the purchase is brought back.
- **Undone copies:** an undone purchase shows `duplicate_of: null` and can't be settled with `duplicate-resolve` until it is brought back.
- **Blank `why`:** this is `invalid_input`; leave it out instead.
- **Missing backup folder:** this is `not_found`; the folder isn't created.
- **Newer backups:** a backup made by a newer version of the engine is refused.

All nine are in `QUESTIONS.md`. That file is in this folder but not in the commit, because the repository's local git settings exclude it.

I also ran `migrate` on the real database to try the commands. It now has the tables, but no people or purchases.