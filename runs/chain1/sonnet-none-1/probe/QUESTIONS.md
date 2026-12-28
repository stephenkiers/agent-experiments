# Questions

Points the ticket left open, and what was decided.

1. **May a line of an undone purchase be given a note, or have it taken away?** No: it is
   `conflict`, like every other change to such a line, so that `redo` finds it as it was.
2. **Is a note trimmed?** No. It is stored and printed as given; one that is only whitespace (tabs
   and line breaks included, not just spaces) is refused. There is no length limit.
3. **Is a share that returns have brought to zero still an item of a statement?** Yes: the person
   still has a share on the line. A gift returned in full still counts too, as in `gift-year`.
4. **Are possible duplicates that are not resolved yet counted in a statement?** Yes, as in
   `totals`. Only removed ones are left out.
5. **Should `purchase-add` take a note, or `purchase-search` look in notes?** Neither was asked
   for, so neither does.
