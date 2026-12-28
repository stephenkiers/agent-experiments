# Questions and what was decided

## purchase-purge

1. **Older backup files still contain a purged purchase. Is that acceptable?** The engine does not
   know where backups are and does not edit them. It keeps the purged id (nothing else) and
   `restore` leaves that purchase out. An older backup restored into a brand new database, which
   never saw the purge, would still bring it back. Delete or remake old backups if that matters.
2. **Is keeping the id all right?** Assumed yes: it says nothing about the purchase, and without it
   `restore` could undo a purge.
3. **Can a purchase already removed by `duplicate-resolve` be purged?** No, it answers `not_found`,
   because its id is already unknown to commands. Its rows therefore stay in the database. If those
   should be erasable too, the check in `src/core/purge.ts` is the place.
4. **What about other purchases flagged as copies of the purged one?** The flag is cleared. They are
   not compared again with each other.
5. **Receipts.** The stored text of a receipt that became the purchase is deleted. A receipt still
   waiting, or one that failed, never became a purchase and is kept, even if its text matches.
   The receipt file on disk is not touched.
6. **Does "from the database" mean the disk too?** The rows are deleted. Postgres reclaims the space
   in its own time, and its logs and server backups are outside the engine.
