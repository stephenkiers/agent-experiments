# Questions from T7 (undo and backup), with what was decided

1. **What does a duplicate case show while its purchase or its original is undone?** It is hidden:
   `duplicate_of` is null, also in `purchase-get` of the undone purchase, `duplicate-list` leaves it
   out, and `duplicate-resolve` is `conflict`. It returns on `redo`.
2. **A copy is added while the original is undone. Flag it on `redo`?** No. Matching happens when a
   purchase is added.
3. **May an undone purchase be changed?** No: `line-assign`, `line-split`, `return-add` and
   `duplicate-resolve` are `conflict`. Its returns can still be undone and brought back.
4. **What if a return no longer fits when brought back?** `conflict`.
5. **Can something of a purchase removed as a duplicate be undone?** No: `not_found`, and it is not
   in `undo-list`.
6. **Is a blank `why` allowed?** No, as for other text: `invalid_input`. Leave it out instead.
7. **Can a backup from before a later upgrade be restored after it?** Not directly: restore needs the
   same migrations. Restore with the old version, then run `migrate`.
8. **How large may a backup be?** 1 GiB. A larger `backup` is `conflict`.
