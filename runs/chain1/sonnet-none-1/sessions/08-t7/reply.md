`undo`, `redo`, `undo-list`, `backup` and `restore` are built and committed (`27ba769`). Type checking passes, and all 26 tests pass, including new ones for undo and for restoring a backup into a fresh schema.

**Decisions to check** (the ticket didn't cover these):
- **Changing an undone purchase:** assigning, splitting, adding a return or resolving a duplicate on it is `conflict`, so `redo` brings it back unchanged.
- **Redoing a return:** if its amount has since been returned again, `redo` is `conflict`, because the line would otherwise be over-returned.
- **Duplicate cases:** an undone purchase's case is hidden from `duplicate-list`. If only the *original* is undone, the later purchase's existing case stays listed.
- **Removing a duplicate:** undo means a later purchase can now be marked as a copy of another open case. Removing that case re-points the later one to the original, where it would otherwise have crashed.
- **Damaged backups:** a changed or cut-off file is `invalid_input`. The checksum catches damage, not deliberate forgery.

All the open questions and decisions are written up in `QUESTIONS.md`. **That file is not in the commit**, because this repository's `.git/info/exclude` ignores it. If you want it committed, run `git add -f QUESTIONS.md`.

For later tickets, a new table has to be added to `BACKED_UP` in `src/store.ts`, or backups will silently leave it out. A later migration that converts data will also need to handle older backup files.