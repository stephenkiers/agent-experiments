# Questions, and what was decided

**The ticket deletes, but ADR 0005 said nothing is ever deleted.** The ticket wins. ADR 0005 now
names `purchase-purge` as the one exception (ADR 0023). `duplicate-resolve`, `undo` and replacing
shares or gift marks still keep what they replace.

**Backups made before a purge still contain the purchase. What about `restore`?** The database keeps
the purged ids, and nothing else about them, and `restore` leaves those out. What cannot be covered:
the backup file itself still holds the data, and restoring it into a different or wiped database
brings the purchase back. If it must be gone everywhere, delete the old backup files and make a new
one.

**Is a purchase removed by `duplicate-resolve` an unknown id?** No. Other commands do not find it,
but it is still stored, so `purchase-purge` deletes it. Otherwise it could never be got rid of.

**The receipt a purchase was read from.** A receipt that waited for its reader is stored with its
full text. It is deleted with the purchase. The receipt file on disk is not touched, and reading it
again adds a new purchase.

**Copies of a purged purchase.** They stay, as purchases of their own, and are no longer flagged as
copies of it. They are not compared with each other again. Purge each one that should go.
