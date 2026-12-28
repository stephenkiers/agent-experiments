# Questions and decisions from the merge of t6, t7 and t8

## Migration and ADR numbers clashed

t6, t7 and t8 each added a migration numbered 0005 and an ADR numbered 0019 (t7 also 0020, t8 also
0019). Migrations are applied by file name (ADR 0004), so two files with the same number could not
both be kept as they were.

Decision: the branches were merged in the order t6, t7, t8, and the later ones were renumbered:

- `0005-gifts.sql` (t6) keeps its name. ADR 0019 (gift) keeps its number.
- `0005-undo-and-backup.sql` (t7) is now `0006-undo-and-backup.sql`. Its ADRs are now
  `0020-undo-marks-and-keeps-what-redo-brings-back.md` and `0021-a-backup-is-every-stored-row-in-one-file.md`.
- `0005-readers-and-waiting-receipts.sql` (t8) is now `0007-readers-and-waiting-receipts.sql`. Its
  ADR is now `0022-a-receipt-waits-when-its-reader-is-down.md`.

Code and comments that cite these ADRs were updated to match. The renumbering is only safe because
none of these migrations had been applied to a shared database when the merge was made. If one had
been, the files would have to be kept under their old names and a new migration added instead.

Please confirm this numbering is what you want.

## Merge conflicts

Conflicts were all "keep both" (gift methods, undo methods, waiting-receipt methods; `undone` and
`reader` fields on purchases; the gift and undo command entries). No behaviour was dropped.
`failWaitingReceipt` in the memory store keeps the `(id, at)` signature of the Store interface and
ignores `at`, as the t8 version did not use it.
