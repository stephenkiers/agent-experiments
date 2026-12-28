I've merged t6 (gifts), t7 (undo and backup) and t8 (columns reader and waiting receipts) into `main` and committed. The type check and all 112 tests pass.

**Problems between the branches that I fixed** (several would not have shown up as merge conflicts):
- **Large waiting receipts:** a backup containing one could not have been restored, because restore's line limit was too small. I raised it to 4 MiB and made backup read fewer rows at a time.
- **Retried receipts:** they could have been assigned by a rule that had been undone.
- **Gifts on undone purchases:** `gift-mark` and `gift-unmark` could still change them. They now fail with `conflict`.
- **Restore checks:** restore now also checks gift occasions and waiting receipts. The in-memory store no longer treats one holding only waiting receipts as empty.
- **Clashing numbers:** all three branches used migration `005` and decision record `0016`. The migrations are now `005` to `007` and the records `0016` to `0018`.

I added tests for how the features affect each other, and one that upgrades a database from before the merge.

**One thing to check:** because two migrations were renamed, a database already migrated from t7 or t8 on its own would not upgrade with the merged code. I assumed no database you care about is in that state. That and the other choices I made are in `QUESTIONS.md`.

**Sandbox:** I first tried the upgrade check by running the old `main` code from a temporary copy. The sandbox denied the symlink that needed, so I wrote it as a test that builds the old schema instead. The test runs also logged a blocked connection to `registry.npmjs.org`; the tests passed without it.

Nothing has been pushed, and the t6, t7 and t8 branches are still there.