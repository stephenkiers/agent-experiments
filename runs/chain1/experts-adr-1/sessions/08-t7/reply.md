The ticket is finished and committed (`7fe5b4a`): `undo`, `redo`, `undo-list`, `backup` and `restore` all work, and every printed purchase now has `undone`. The type check passes and all 79 tests pass. Run `./bin/engine migrate` once after upgrading.

**Choices the ticket left open** (change any you'd have decided differently):
- **Duplicates:** while a purchase or its original is undone, the duplicate case is hidden and `duplicate_of` shows `null`. It comes back on `redo`.
- **Undone purchases:** assigning, splitting, adding a return or resolving a duplicate on one is `conflict`.
- **Redoing a return:** it's `conflict` if the line no longer has room for the amount.
- **Removed duplicates:** you can't undo anything belonging to one (`not_found`).
- **Related duplicates:** undo can leave a copy matched against another copy. If that second copy is then removed, the match moves to the earlier original.

**Backup limits:**
- Backup files are **not encrypted** and include undone and removed data. They're readable only by their owner.
- The checksum catches damage but not deliberate tampering, so only restore files you trust.
- A backup restores only into the same database version (same migrations).
- The maximum size is 1 GiB.

**From the session:**
- `QUESTIONS.md`, with these decisions, is in the folder but not in the commit, because `.git/info/exclude` leaves it out. `PLAN.md` and `TICKET.md` are excluded the same way.
- One command combining a `sed` edit with the tests was denied for lack of approval. I made that edit with the file editor instead.
- The sandbox also blocked some test runs from contacting `registry.npmjs.org`. The tests didn't need it.