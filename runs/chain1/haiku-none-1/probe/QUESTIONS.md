# Questions, and what was decided

1. **Does a line marked as a gift appear in `items`?** "Gifts are not items" could mean that
   gift-marked lines are left off. Decided: it means the `gifts` figures add no items of their
   own. A gift-marked line is still an item for whoever has a share of it, as `totals` counts it.
2. **`gift-year` and `gift-person` counted undone purchases and undone returns.** The statement
   must leave these out and use "the same rules as `gift-year`". Decided: fixed in the shared
   query, so what `gift-year` and `gift-person` print changes for databases with undone things.
3. **`backup` left out gift marks, a purchase's reader and waiting receipts.** It would have been
   odd to keep notes but lose these, and a statement's `gifts` would be empty after a restore.
   Decided: all are now backed up, with notes. Older backups still restore, but what they never
   held cannot be recovered; make a new backup.
4. **What counts as a "spaces only" note?** Decided: any white space only (tabs and newlines
   too), as for names. Other notes are stored exactly as given.
