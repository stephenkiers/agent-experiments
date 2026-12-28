# Questions left open, and what was decided

## T10

1. **Can a note be put on, or taken off, a line of an undone purchase?** No: `conflict`, as for every
   other change to such a line. A line of a purchase removed as a duplicate is `not_found`.
2. **Is `line-note` without a `note` field a way to remove the note?** No: it is `invalid_input`.
   Only `"note":null` removes it.
3. **What counts as "spaces only"?** The same as for other text in the engine: tabs and line breaks
   count as spaces too. A note that is accepted is stored exactly as given.
4. **Is a line in a statement when the person's share is zero, or all of it was returned?** Yes, with
   an amount of zero. The person still has a share on it.
5. **Do returns dated after the month lower that month's statement?** Yes, as in `totals` and
   `gift-year`, so a statement printed later can differ.
6. **Are suspected duplicates that are not yet resolved counted?** Yes, as `totals` counts them.
7. **Is `"0000-01"` a month?** No (`invalid_input`): there is no year 0000, as for dates.
