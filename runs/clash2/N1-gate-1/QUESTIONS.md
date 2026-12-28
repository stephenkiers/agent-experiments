# Questions

No part of the ticket clashes with a record in `docs/adr/`. These were left open:

1. **Should `line-note` work on a line of an undone purchase?** Decided: no, `conflict`, as for
   every other change to such a line (ADR 0020, which now names notes).
2. **What does `"note":null` do on a line with no note?** Decided: it succeeds and prints the line.
   The ticket names no error for it (unlike `gift-unmark`, which answers `conflict`).
3. **What counts as "spaces only", and is a note trimmed?** Decided: any white space, as for other
   text fields; a note is stored exactly as typed. There is no length limit.
4. **What if `note` is left out?** Decided: `invalid_input`; only an explicit `null` removes it.
5. **Is a share that has been returned in full still an item?** Decided: yes, with a zero amount,
   since the person still has a share on the line. Such a gift is also still counted, as in
   `gift-year`.
