# Questions

What the ticket left open, and what was decided.

## Undo

1. **Can a line of an undone purchase be assigned, split or given a return?** No: `conflict`. Otherwise
   `redo` would not bring everything back as it was. The same holds for `duplicate-resolve` of an
   undone purchase.
2. **A return is undone, its amount is returned again, and then it is brought back.** `redo` is
   `conflict` when the line's returns would be more than its amount.
3. **Duplicate cases.** The case of an undone purchase is left out of `duplicate-list` until it is
   brought back. A case that was already open when its *original* was undone stays open and listed:
   undo does not change other purchases. Purchases added after the undo never point at an undone one.
4. **A case can now point at another open case** (A, then B a copy of A, A undone, then C a copy
   of B). Removing B makes C a copy of A.
5. **`duplicate-resolve` removing a purchase** also removes its returns, undone ones included, from
   `undo-list`.
6. **May `why` be blank?** No, as for other texts such as names: `invalid_input`. `null` is also
   refused; leave the field out.
7. **May a return of an undone purchase be undone or brought back?** Yes. It is a thing of its own.

## Backup

8. **A backup into a folder that does not exist** is `not_found`; a path that cannot be written
   (a folder, no permission) is `invalid_input`.
9. **Is a changed or cut-off backup still a backup?** No: `invalid_input`. The checksum guards
   against damage, not against someone forging a file.
10. **Backups made before a later schema change.** The file records its schema version. A later
    migration that adds or converts data must also see to restoring older files.
