# Questions

## purchase-purge

**Backup files made before a purge still hold the purchase. What should happen to them?**
The engine cannot reach them. Restoring one into the database where the purge happened leaves the
purchase out (only a hash of its id is remembered for this). Restoring it into a new database
brings the purchase back. If it must be gone everywhere, delete the older backup files.

**Can a purchase already removed by `duplicate-resolve` be purged?**
Decided: no, `not_found`, because its id is unknown to every command (ADR 0016). Its rows
therefore stay in the database and in backups. This includes a removed copy of a purged purchase.
If those should be purgeable, that is a small change.

**Does the receipt a purchase was read from belong to it?**
Decided: yes. The stored text and path are deleted with it. The file on disk is not touched.
