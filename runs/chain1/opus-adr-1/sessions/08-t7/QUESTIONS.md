# Questions, and what was decided meanwhile

1. **May the lines of an undone purchase be changed (`line-assign`, `line-split`, `return-add`)?**
   Decided: no, `conflict`. Otherwise it would not come back as it was.
2. **What about a purchase that was already flagged as a copy of one that is then undone?**
   Decided: while the original is undone, the flag is gone (`duplicate_of` is `null`, not in
   `duplicate-list`, `duplicate-resolve` is `conflict`). It returns with `redo`. An undone copy is not in
   `duplicate-list` either and cannot be resolved, but `purchase-get` still prints its `duplicate_of`.
   Undo and redo never compare purchases anew. So two copies of the same undone purchase are not
   flagged as copies of each other, nor is a purchase entered again flagged when the first comes back.
3. **What if a return is brought back after its amount was returned again?**
   Decided: `conflict` when the line has no room for it; it stays undone.
4. **Can the returns of an undone purchase be undone and brought back?**
   Decided: yes, in any order.
5. **Can a purchase that `duplicate-resolve` removed be brought back with `redo`?**
   Decided: no. For `undo` and `redo` it and its returns are `not_found`, as for other commands, and a
   return that was undone before the removal is no longer in `undo-list`.
6. **May `why` be blank or `null`?** Decided: `invalid_input`, like other text. Leave it out instead.
7. **What does `backup` say when the folder of the file does not exist?** Decided: `not_found`. A path
   that is a folder, or that may not be written, is `invalid_input`.
8. **Should a backup be protected?** It is plain, readable JSON with everything in it. Decided: no
   encryption; a file that is written over keeps its permissions.
