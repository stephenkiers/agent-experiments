# Questions

## C1: purchase-purge

- **Can a purchase that `duplicate-resolve` removed be purged?** Its rows are still stored, but its
  id is unknown to every command (ADR 0016). Decided: `not_found`, as for any other command. If
  people need those gone too, purge should accept them.
- **What about backups made before the purge?** The files are left as they are. Restoring one into
  this database leaves the purged purchase out; restoring into another database brings it back.
- **Is it all right to keep anything about a purged purchase?** Decided: only a SHA-256 of its id
  and of its receipt's id, so that `restore` can leave them out.
- **Does the receipt kept from a reader outage belong to the purchase it became?** Decided: yes, it
  is deleted, since it holds the receipt's text. Other receipts still waiting are not touched, even
  if their text is the same.
- **A purchase was flagged as a copy of the purged one.** Decided: the flag is deleted. It is not
  compared again with other purchases.
