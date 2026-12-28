# Questions met while merging t6, t7 and t8

**Do undone purchases and returns count in gifts?** No. An undone thing counts nowhere, so
`gift-year` and `gift-person` leave it out, and `gift-mark` and `gift-unmark` on a line of an undone
purchase are `conflict`, like other changes to its lines.

**What does a backup hold?** Everything stored, so it now also holds the gift fields, the reader of
each purchase and the waiting receipts. A database with only a waiting receipt is not new.

**In what order do the three new migrations run?** Each branch had its own migration 4. On main they
are 4 (gifts), 5 (undo) and 6 (readers). This takes it that no database you want to keep was migrated
by one of the branches alone. Such a database would skip the merged migration 4. Likewise, `restore`
refuses a backup written on the t7 branch alone, because its schema version differs.
