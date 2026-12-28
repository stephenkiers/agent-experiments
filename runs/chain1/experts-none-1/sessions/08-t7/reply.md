Undo, redo, `undo-list`, `backup` and `restore` are built and committed on `t7` ("T7: undo and backup"). The type check is clean and all 44 tests pass, including the 36 that passed before I started.

The new tests cover:
- undo and redo of purchases, returns and rules;
- a backup restored into a second schema, where every read output matches and later commands give the same ids;
- damaged or tampered backup files;
- restoring into a database that isn't new;
- a 40,000-row restore.

**`QUESTIONS.md` is written but not committed.** This repository's `.git/info/exclude` lists it, so Git ignores it. That looks deliberate, so I didn't force it. To include it, run `git add -f QUESTIONS.md && git commit -m "T7: open questions"`.

The decisions most worth checking:
- **Changing undone purchases:** assigning or splitting a line, adding a return, or resolving a duplicate on one is a `conflict`.
- **Redoing a return:** if that amount has since been returned again, `redo` is a `conflict`.
- **Duplicate cases:** if either purchase in a case is undone, the case is hidden until `redo`.
- **Old backups:** a backup only restores on the same schema version. The next ticket that adds a migration will need to decide how to read older files.
- **File permissions:** backup files are readable only by the user who made them, even when writing over an existing file.