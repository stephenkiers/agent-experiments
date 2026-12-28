# Questions for the person

## C1 clashes with ADR 0005: should `purchase-purge` really delete?

**Not built, waiting for your decision.** The ticket asks to remove a purchase and everything
belonging to it from the database for good. `docs/adr/0005-nothing-is-deleted.md` says "No command
removes a row for good", and a ticket does not overrule a record. So no row is deleted, and the
record is unchanged.

**Built instead:** `purchase-purge` marks the purchase as removed. It prints `{"purged":"<id>"}`,
no command finds the purchase or anything of it afterwards, no command can bring it back, and an
unknown id is `not_found` (ADR 0023).

**What this means, despite the name "purge":**

- The purchase, its lines, shares, returns, gift marks and undo reasons are still in the database
  and in every later backup. If it was someone else's receipt, their data is still stored.
- A receipt that waited for its reader also keeps its whole text and file path.
- A backup made before the purge still holds the purchase as live. Restoring it into an empty
  database brings it back.

**To decide:** should ADR 0005 allow this one command to delete rows? If yes, change the record
(and ADR 0021 and 0023 as needed). The command would then delete the rows, including those already
purged, and would have to settle what happens to later purchases flagged as copies of it, to
receipts that became it, and to older backup files.

## Can a purchase already removed by `duplicate-resolve` be purged?

Decided: no, it answers `not_found`, since ADR 0016 makes its id unknown. `duplicate-resolve`
still answers `conflict` for it, as before, but `not_found` for a purged one. If rows are ever
really deleted, these removed purchases should be purgeable too.
