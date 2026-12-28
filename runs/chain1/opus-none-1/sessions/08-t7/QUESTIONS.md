# Questions

What T7 left open, and what was decided.

1. **Can a return be brought back when its amount was returned again in the meantime?** No: if the
   returns together would be more than the line, `redo` is `conflict` and nothing changes.
2. **Can the lines of an undone purchase still be changed?** Yes. `line-assign`, `line-split`,
   `return-add`, and undoing or bringing back its returns, work as before, because the ticket does
   not forbid it. The changes show in `purchase-get`, and count once the purchase is brought back.
3. **Is an undone purchase itself shown as a copy of another?** No. While it is undone its
   `duplicate_of` is `null`, it is not in `duplicate-list`, and `duplicate-resolve` on it is
   `conflict`. All of that comes back with `redo`.
4. **What happens to undone returns of a purchase removed with `duplicate-resolve`?** They are
   removed with it, and are no longer in `undo-list`.
5. **May `why` be blank?** No, that is `invalid_input`, as for the other texts. Leave it out instead.
6. **Does an undone rule keep the same rule from being suggested?** No. `rule-suggest` works as if
   the undone rule did not exist.
7. **What if the folder for a backup does not exist?** It is `not_found`; the folder is not made. A
   path that cannot be written, such as a folder, is `invalid_input`.
8. **What if a restore has both a bad file and a database that is not empty?** The file is checked
   first, so it is `not_found` or `invalid_input`.
9. **What counts as "not a backup written by this engine"?** Also a backup that was changed or cut
   short (the file holds a checksum), and one made by a newer version of the engine. Backups are
   not encrypted: anyone who can read the file can read the purchases.
