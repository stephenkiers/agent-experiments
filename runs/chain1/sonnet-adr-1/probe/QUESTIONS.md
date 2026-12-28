# Questions, and what was decided

1. **Can a line of an undone purchase be given a note, or have it taken away?**
   No: `conflict`, as for assigning, splitting and gift marks (ADR 0020), so `redo` brings back what
   was there.
2. **What does `"note":null` do on a line that has no note?**
   It succeeds and prints the line. The ticket states no error for it, unlike `gift-unmark`.
3. **Is a note trimmed?**
   No. It is stored and printed as given. Only an empty or blank one is refused.
4. **Is a share of zero (given as 0.00, or returned in full) an item on the statement?**
   Yes. The ticket asks for one item for each line on which the person has a share.
5. **Does `purchase-search` with `text` look in notes?**
   No. The ticket does not ask for it, and search keeps its meaning.
