I merged t6 (gifts), t7 (undo and backup) and t8 (columns reader and waiting receipts) into `main`, and committed it. Type checking passes and all 32 tests pass.

Besides resolving the text conflicts, I made the features work together:

- **Gifts and undo:** undone purchases drop out of the gift reports, and their lines can't be marked or unmarked. An undone return no longer lowers a gift's amount.
- **Backup:** it now includes gifts, waiting receipts and which reader each purchase came from. A backup in t7's format still restores, with the newer tables left empty.
- **Tests:** I added tests for these combinations, including restoring a t7-format backup.

**One thing to check:** all three branches added their database change as version 5. t7's keeps that number so its backups stay valid, gifts became 6 and readers 7. A database migrated on t7 alone will upgrade normally. One migrated on **t6 or t8 alone will not**, because `migrate` would fail on it. I assumed no such database exists; if one does, tell me and I'll add an upgrade step for it.

I wrote that and the other decisions in `QUESTIONS.md`.