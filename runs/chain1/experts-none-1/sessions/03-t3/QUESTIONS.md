# Open questions and what was decided

- **Duplicates that were stored before this ticket.** Are they flagged? Yes: `migrate` makes them
  open cases, as if they had been added with this rule in place.
- **What counts as the "total"?** The purchase's `total`, which returns do not change. Returns are
  ignored when looking for duplicates.
- **What is a space, and a capital letter?** Only the ordinary space (U+0020) is stripped from the
  ends of a merchant; tabs and other white space count. Capitals are folded with JavaScript's
  `toLowerCase()`.
- **A removed purchase.** `purchase-get` on it, and `line-assign` or `return-add` on its lines, give
  `not_found`. `duplicate-resolve` on it gives `conflict`, as it is a known id but not an open case.
  It is kept in the database, marked as removed.
- **Removing a purchase that has returns or assignments.** Allowed; they stop counting with it.
- **A line reassigned after a return.** `totals` takes past returns off whoever the line is for now.
- **Several returns on a shared line.** Each return is split and rounded on its own, not their sum.
  A line has at most one share today. With more, repeated leftover cents could take more off a
  share than it holds, which the ticket that adds shared lines will need to settle.
