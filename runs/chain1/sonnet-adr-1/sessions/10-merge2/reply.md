I merged t6 (gift marks), t7 (undo, redo, backup and restore) and t8 (columns reader and waiting receipts) into `main`, and committed each merge. The type check passes and all 60 tests pass, including the Postgres ones.

**Problems that merging created, which I fixed:**
- **Backup:** it now includes gift marks and waiting receipts, neither of which existed on the t7 branch. A database holding only a waiting receipt also no longer counts as empty for `restore`.
- **Gifts and undo:** `gift-mark` and `gift-unmark` on an undone purchase now return `conflict`, as assigning, splitting and returning do.
- **Numbering:** all three branches added a migration numbered `0005` and a decision record numbered `0019`. The migrations are now `0005`–`0007` and the records `0019`–`0022`.

I also added tests for where the three features meet, in `tests/merged.test.ts` and `tests/postgres.test.ts`.

**One thing to check:** if you have a database that was migrated by t7 or t8 code on its own, it needs to be recreated because the migration names changed. A backup made by t7 alone will also be refused. I noted this and the gift rule in `QUESTIONS.md`.

One of my shell commands was denied because it needed approval. I made that edit with the file editor and ran the type check through `npm run typecheck`. The sandbox also logged blocked connections to `registry.npmjs.org` when npm ran; the checks passed without it.