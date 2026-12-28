# Questions and what was decided

## May a gift be marked or unmarked on a line of an undone purchase?
No, it is a `conflict`, like assigning, splitting and returning, so that `redo` brings back what was
there (ADR 0020).

## Three branches each added a migration numbered 0005. Which keeps it?
Merge order: `0005_gifts`, `0006_undos`, `0007_readers`. None had reached main. A database that was
migrated by the t7 or t8 code on its own would not match these names and has to be made anew, and a
backup made by the t7 code alone is refused as coming from a different engine. The records that
shared a number were renumbered the same way (0019 to 0022).
