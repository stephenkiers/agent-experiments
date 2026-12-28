# Questions and what was decided

- **May a note be changed on a line of an undone purchase?** No, `conflict`, like assigning,
  splitting and gift marks (ADR 0020), so `redo` brings back what was there.
- **Is `"note": null` on a line with no note an error?** No. It prints the line and changes
  nothing.
- **Is a note trimmed?** No. It is stored as typed; only an empty or all-space one is refused. Tabs
  and line breaks count as spaces for that check, as for other text fields.
- **Does a share of 0.00 (for example, fully returned) make a statement item?** Yes. The person
  still has a share on the line.
- **Does a return dated in another month change a statement?** Yes. It is taken off the month of
  the purchase, as `totals` and `gift-year` take off every return.
