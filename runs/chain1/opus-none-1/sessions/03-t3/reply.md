The ticket is done: returns and duplicates both work as described and are committed on `t3` (`bd534ed`). All 28 tests and the type check pass. I also upgraded a database made by the previous version, and its purchases came through intact.

- **Returns:** `return-add` is in, lines and purchases show `returned`, and `totals` counts what is left. If a line is reassigned, its returns follow it to the new person or project.
- **Duplicates:** `duplicate-list` and `duplicate-resolve` are in, and every purchase shows `duplicate_of`, including those read from receipts.

The ticket left four things open. My decisions are in `QUESTIONS.md`:

1. **Split lines:** a share never goes below zero. Following the ticket's rounding rule exactly, many small returns could push the first share negative, so the other shares cover what it can't give. No command splits a line yet, so this doesn't come up today.
2. **Removed purchases:** they are deleted for good, along with their lines, shares and returns. Resolving one again gives `not_found`.
3. **Older purchases:** existing look-alikes will show up as open cases after `migrate`.
4. **Return dates:** a return may be dated before its purchase, since the ticket doesn't forbid it.

`QUESTIONS.md` is in the folder but not in the commit, because this repository's local git settings exclude it (`.git/info/exclude`). I left that as it was.