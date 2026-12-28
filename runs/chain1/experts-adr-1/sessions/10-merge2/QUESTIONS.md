# Questions

Choices made while merging t6, t7 and t8, where no ticket said how two of them meet.

**Can a gift mark be changed while its purchase is undone?** No. `gift-mark` and `gift-unmark` are
`conflict`, like the other changes to an undone purchase. The gift reports leave the purchase out
until it is back.

**Can a receipt that was waiting be left in a backup?** Yes. A backup holds the waiting receipts with
their text, and they can be retried after a restore. The longest row a restore accepts was raised to
4 MiB to fit the largest one.

**What becomes of the branches' migrations and records, which shared the number 005 and 0016?** The
migrations are now `005_gifts`, `006_undo` and `007_readers`, and the records 0016 to 0018. This
assumes no database that matters was migrated from t7 or t8 alone: one that was would not be upgraded
by the merged code, because a migration is known by its file name.
