# Questions

## C1: "remove for good" clashes with ADR 0005 (needs your decision)

TICKET.md asks `purchase-purge` to remove a purchase and everything that belongs to it from the
database for good. ADR 0005 says no command removes a row for good, and a ticket does not overrule
a record.

**Built:** the command, its output and `not_found`. Afterwards no command finds the purchase or
anything that belonged to it, and no command brings it back.

**Not built:** deleting the data. The merchant, lines, shares, returns, gift marks and any receipt
text kept for a retried receipt are all still in the database and in later backups. Someone with
database or backup file access can read them. Do not tell people their data has been erased.

**To decide:** should purge be an exception to ADR 0005? If so, change that record (and 0023). The
command would then delete the rows, and would also have to settle what happens to other purchases
flagged as copies of the purged one, to undo records, and to waiting receipts that became it.

## C1: older backups

A backup made before a purge still holds the purchase, and `restore` into an empty database brings
it back. Deleting rows would not change this. I left backup files and `restore` as they are.
Should old backups be destroyed or rewritten after a purge? That would be outside the engine today.

## C1: a purchase already removed as a mistaken duplicate

`duplicate-resolve` with `keep: false` already makes a purchase unknown, so `purchase-purge` on it
answers `not_found`, and `duplicate-resolve` still answers `conflict` for it (ADR 0016). If erasing
is allowed later, these purchases will need a way to be erased too.
