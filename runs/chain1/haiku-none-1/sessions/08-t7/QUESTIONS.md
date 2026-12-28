# Questions and decisions (T7: undo and backup)

Nobody answered during this work, so these are the choices made where the ticket was open.
Each can be changed; the tests in `test/undo.test.ts` cover the behaviour as written here.

1. **Restore: which check comes first.** On a database that already holds data, `restore` prints
   `conflict` even when the file is missing or is not a backup. The order is: file read
   (`not_found` if it does not exist), then the emptiness check (`conflict`), then the backup
   check (`invalid_input`). Either order fits the ticket; this one keeps "nothing changes" simplest.

2. **Redo of a return that would overfill its line.** While a return is undone, its line can be
   returned again up to the full line amount. Bringing the first return back would then take the
   line over its amount, so `redo` prints `conflict` and nothing changes. The ticket says redo
   brings the thing back as it was, but a line over its amount is not a state the engine allows.

3. **Undone purchases and the other commands.** `line-assign`, `line-split`, `return-add` and
   `duplicate-resolve` still work on a line or purchase that is undone. Its effects count nowhere
   until it is redone, and then they are all there. The ticket does not say they must refuse.

4. **Duplicate cases.** `duplicate-list` leaves out undone purchases, since they are not in
   `purchase-list`. An undone purchase is never matched as the original of a new purchase. A
   purchase that already points at an undone original keeps its `duplicate_of` value.

5. **Rules and suggestions.** `rule-suggest` no longer counts an undone rule as covering a
   description, so the suggestion comes back while the rule is undone. Lines the rule assigned
   before the undo keep their reason (`by: "rule"`), as the ticket says.

6. **Backup file layout.** One JSON document: `{"format":"engine-backup","version":1,"tables":{…}}`,
   with every stored row, including `seq` (which gives the order) and the undone rows. Amounts
   and sequence numbers are kept as strings, as the database returns them.

7. **Fix found on the way (not in the ticket).** Removing a duplicate case (`duplicate-resolve`
   with `keep: false`) did not delete the `line_shares` of its lines, so removing a split case
   failed on the foreign key. It now deletes them, and it also removes the undo records of the
   purchase and of its returns.
