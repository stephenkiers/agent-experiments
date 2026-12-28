# Questions

## `purchase-purge` asks for something ADR 0005 rules out: should rows really be deleted?

**The clash.** The ticket says `purchase-purge` removes a purchase and everything belonging to it
"from the database for good". `docs/adr/0005-nothing-is-deleted.md` says no command removes a row
for good. A ticket does not overrule a record, so deleting from the database was **not built**, and
ADR 0005 is unchanged.

**What was built.** `purchase-purge` marks the purchase removed. It prints `{"purged":"<id>"}`, no
command finds the purchase, its lines or its returns afterwards, no command can bring it back, and
an unknown id is `not_found` (ADR 0023).

**What this means until you decide.** The data is **not erased**, although the command's name and
output suggest it is. All of it is still in the database: the purchase, lines, shares, returns, gift
marks, undo records and, for a purchase read from a receipt, the receipt's text if it had to wait
for its reader. Backups made afterwards contain it too. Do not rely on this command where someone
else's receipt must actually be erased.

**For you to decide.**

1. Keep it as built, and perhaps change the ticket's wording (or the command's name).
2. Make an exception to ADR 0005 for `purchase-purge`, and have it delete the rows. That work
   would also need to settle:
   - Later purchases flagged as duplicates of the purged one refer to its row, so their stored flag
     and reason would have to be cleared.
   - A settled receipt that became the purchase refers to it and may hold its text.
   - A purchase already removed by `duplicate-resolve` is `not_found` here, so its rows could not
     be deleted this way.
   - Backup files made earlier would still hold the purchase, and restoring one into an empty
     database would bring it back. The engine cannot reach those files.
