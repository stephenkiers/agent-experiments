Returns and duplicate detection are both built and committed (`6e5e65c`). The type check passes and all 15 tests pass, including new ones for both features and for upgrading a database that already has purchases.

**What's new**
- `return-add` records returns, and lines and purchases now show `returned`.
- `totals` counts what is left after returns, using whoever each line is assigned to now.
- Purchases now show `duplicate_of`, and `duplicate-list` and `duplicate-resolve` are available.

**Decisions to check** (all are in `QUESTIONS.md`)
- **Existing data:** `migrate` also marks copies that were already stored, so old purchases can appear in `duplicate-list`.
- **Removal is permanent:** `"keep": false` deletes the purchase with its lines, shares and returns. Later commands on it answer `not_found`.
- **Split returns:** if a line ever has several shares, repeated rounding could push one share below zero. A share with nothing left is skipped and the cent goes to the next one. No current command creates more than one share per line.

`QUESTIONS.md` is in the folder but **not in the commit**, because `.git/info/exclude` lists it. I left that rule alone. To commit the file anyway, run `git add -f QUESTIONS.md && git commit -m "Add open questions"`.