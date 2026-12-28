# Questions, and what was decided

## purchase-purge

1. **Do earlier backup files count as "nothing can bring it back"?** A file made by `backup` before
   the purge still holds the purchase, and `restore` of it into an empty database brings it back.
   Decided: the ticket is about the database, so backup files are left alone. Delete old backups
   and make a new one if the purchase must not survive anywhere.
2. **Can a purchase removed by `duplicate-resolve` with `keep: false` be purged?** Its id is unknown
   to every command (ADR 0016). Decided: `not_found`. Its rows therefore stay in the database, and
   no command can purge them. If they should be purgeable, this is a small change.
3. **What about the receipt a purchase was read from after waiting?** Decided: it belongs to the
   purchase and is deleted, text included. The receipt file on disk is not touched, and reading it
   again adds a new purchase.
4. **What about purchases flagged as a copy of the purged one?** Decided: the flag goes. If two such
   copies are also copies of each other, they are not flagged against each other.
5. **Must the bytes be wiped from the server's disk?** Decided: no. The rows are deleted; Postgres
   may keep the old bytes in its files and logs until it reuses them.
