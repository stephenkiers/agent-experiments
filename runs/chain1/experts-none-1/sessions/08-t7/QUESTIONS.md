# Open questions from T7, and what was decided

1. **May the lines of an undone purchase be changed?** No. `line-assign`, `line-split`, `return-add` and `duplicate-resolve` on it are `conflict`, so that `redo` brings it back as it was.
2. **May a return of an undone purchase be undone or brought back?** Yes. Undoing the purchase does not touch its returns.
3. **What if bringing back a return would make the returns more than the line?** (Its amount may have been returned again meanwhile.) `redo` is `conflict`.
4. **What of purchases removed by `duplicate-resolve`, and their returns?** `undo` and `redo` say `not_found`, and `undo-list` leaves them out.
5. **What of a duplicate case when one of its two purchases is undone?** It is not listed, and resolving it is `conflict`. It is back after `redo`.
6. **What may `why` be?** Text that is not blank. `null` and `""` are `invalid_input`. `redo` ignores it, and forgets the stored one.
7. **Does `purchase-search` take `include_undone`?** No, only `purchase-list`. It must be `true` or `false`.
8. **Can a later version of the engine restore an older backup?** Not as things stand: a backup is restored only by an engine with the same schema version. A later ticket that adds a migration has to decide how to read old backups.
9. **What if the backup target is a link, or not writable?** A link is written through. A file that is not writable, a folder or a device is `invalid_input`, and a missing parent folder is `not_found`.
10. **Who may read a backup file?** Only the user who made it (mode `0600`), since it holds everything. This also applies when an existing file is written over.
