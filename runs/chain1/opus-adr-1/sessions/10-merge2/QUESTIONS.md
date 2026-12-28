# Questions

Asked while merging t6 (gifts), t7 (undo and backup) and t8 (readers and waiting receipts).

- **May a line of an undone purchase be marked or unmarked as a gift?** No, it is a `conflict`, the
  same as assigning, splitting and returning, so that the purchase comes back as it was.
- **Can a gift mark be undone with `undo`?** No. `undo` takes a purchase, a return or a rule;
  `gift-unmark` is there for gifts.
- **Must backups made on branch t7 still restore?** Yes. Backups now also hold gifts, the reader of a
  purchase and waiting receipts, so their version is 2; version 1 is still read.
- **Were databases kept that branch t7 or t8 itself migrated?** Taken to be no. All three branches had a
  migration 0005; undo is now 0006 and readers 0007, as in earlier merges. Such a database cannot be
  migrated further. From a t7 one, make a backup with t7 and restore it here. Databases made by `main`
  or by t6 migrate as usual.
