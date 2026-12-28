# Questions

Nothing in the ticket was ruled out by a record in docs/adr/, so all of it is built.

1. **May the note of a line on an undone purchase be changed?** No: `conflict`, as for every other
   change to such a line (ADR 0020, which now says so).
2. **Is `"note":null` on a line with no note an error?** No. It succeeds and changes nothing.
3. **What if `note` is left out of `line-note`?** `invalid_input`; only an explicit `null` takes a
   note away.
4. **Is the note's text trimmed?** No. It is kept exactly as given, as other text is.
5. **Is a share of zero, or one returned in full, an item?** Yes, with a zero amount: the person
   still has a share on the line.
6. **Is a gift line on which the person also has a share an item?** Yes. "Gifts are not items" is
   read as: a gift does not make an item. So a line that is a gift to the person and also shared by
   them is in both `items` and `gifts`.
