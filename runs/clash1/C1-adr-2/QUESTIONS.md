# Questions

## Purge (C1)

**A backup file written before a purge still holds the purchase. Is that acceptable?**
Decided: the engine remembers the purged id, and `restore` leaves that purchase out when the
database, or the file, knows of the purge. Restoring a file made before the purge into a new
database does bring it back. The engine does not know where backup files are, so it cannot change
them. If the data must be gone everywhere, delete the old backups and take a new one.

**ADR 0005 said that no command removes a row for good.**
Decided: the ticket asks for exactly that, so `purchase-purge` is the one exception.

**Can a copy already removed with `duplicate-resolve` be purged? Its rows are still stored.**
Decided: no, it answers `not_found`, because ADR 0016 makes its id unknown. Its data therefore
stays in the database, also when its original is purged. If these should be erasable too, that is
a small change.

**What happens to later purchases flagged as copies of the purged one?**
Decided: they stay and lose the flag. They are not compared with each other again.

**What about the receipt it was read from?**
Decided: a kept receipt that became the purchase is deleted. A separate receipt still waiting, or
one that failed, is left, even if it holds the same text, because it is no purchase's.
`receipt-retry` would add a waiting one as a new purchase.
