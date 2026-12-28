# Questions met while merging t6, t7 and t8, and what was decided

**Had any database or backup been made by one of the branches on its own?**
Each branch added its schema step as version 5, so only one could keep that number. t7's (undo)
keeps it, because its backup files record the version: a backup made on t7 is still restored, and a
database migrated on t7 upgrades normally. Gifts are now version 6 and readers version 7. A database
migrated on t6 or t8 alone would not upgrade (`migrate` would fail). I assumed there is none.

**What do gifts do with undone things?**
An undone purchase's gifts are left out of `gift-year` and `gift-person`, and `gift-mark` and
`gift-unmark` on its lines are `conflict`, like other changes to its lines. An undone return no
longer lowers a gift's amount.

**What is in a backup?**
Everything stored, so gifts, waiting receipts and the reader of each purchase too. A database that
holds only waiting receipts is not new, so `restore` refuses it.

**Can a gift mark or a waiting receipt be undone with `undo`?**
No. `undo` still takes purchases, returns and rules only.
