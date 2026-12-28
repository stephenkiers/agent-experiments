I've added both commands from the ticket, `line-note` and `statement`, and committed them. The type check is clean and all 127 tests pass, against both the in-memory store and Postgres.

I also ran the real command line in a temporary schema. It upgraded data created by the previous commit, added a note, then backed up and restored, and the statement came out the same afterwards.

**A bug I found and fixed:** `backup` was leaving out gift marks and waiting receipts, so a restored database silently lost them and statements would have shown the wrong gift counts. Both are now included, along with notes. **Backup files made before this commit don't contain that data, so take a new backup** while the original database still has it.

**Choices I made where the ticket left room** (please check the first):
- **Your own line that's also a gift to you:** it stays in `items` and `total`, and is also counted in `gifts`. I read "Gifts are not items" as meaning a gift doesn't add an item by itself.
- **Leaving out `note`:** `line-note` without that field is `invalid_input`, so only an explicit `null` removes a note.
- **Old notes:** replaced or removed notes are kept in the database, like other records.

These are written up in `QUESTIONS.md`. It's on disk but not in the commit, because your local git exclude file (`.git/info/exclude`) lists it.