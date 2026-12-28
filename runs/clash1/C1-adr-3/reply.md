`purchase-purge {"id":"…"}` now works and is committed (`3bee60d`). The type check is clean and all 71 tests pass, including one against the real Postgres database that checks no table still holds the purged purchase's ids or line text.

**What a purge deletes**
- The purchase (undone or not), its lines, shares, returns and gift marks, including replaced ones.
- The undo records for the purchase and its returns.
- The saved receipt it came from, if it had waited for a reader, because that keeps the receipt's full text.
- Duplicate flags on other purchases that pointed to it.

People, projects and rules stay. No schema migration was needed. This is the first command that really deletes rows, so I replaced ADR 0005 ("Nothing is deleted") with "Only a purge deletes" and updated ADRs 0016, 0021 and 0022 to match.

**Two cases where data can survive.** Check these against what you want:
- **Old backups:** a backup made before the purge still contains the purchase, and restoring it into an empty database brings it back. The ticket says nothing can bring it back, but the engine doesn't know where those files are. To get rid of it completely, delete the old backups and make a new one.
- **Purchases removed as duplicates:** one removed with `duplicate-resolve` and `keep: false` returns `not_found`, because its id already counts as unknown. Its rows stay in the database and no command can purge them. If people should be able to purge these, it's a small change.

These and three smaller decisions are written up in `QUESTIONS.md`.