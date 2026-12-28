# Open questions, and what was decided

1. **Can a note be changed on a line of an undone purchase?** No: `line-note` answers `conflict`,
   as assigning, splitting and gift marks do, so that `redo` brings back what was there (ADR 0020).
2. **What does `"note":null` do on a line that has no note?** It succeeds and prints the line, since
   the line ends up as asked. (`gift-unmark` answers `conflict` in the like case.)
3. **Is a `note` field that is left out the same as `null`?** No: it is `invalid_input`, so a note is
   never taken away by accident.
4. **Are spaces around a note trimmed?** No: it is kept exactly as written. Only a note that is
   empty or all spaces is refused.
5. **Is a share of zero, or one returned in full, a statement item?** Yes, with amount zero: the
   person still has a share on the line.
