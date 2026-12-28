# Questions and what was decided

1. **The ticket sets no upper limits. Are some wanted?** Decided: yes (PLAN.md step 3), listed in
   README.md. An input beyond them is `invalid_input`, though the ticket's wording alone would allow it.
2. **What code is a failure that is not the caller's (no database, not migrated)?** The contract has
   none. Decided: add `internal_error`.
3. **Are `"007.00"` and `"0.00"` amounts?** Decided: yes, both are digits with two decimals.
4. **How strict is the `plain` layout?** Decided: headers in the ticket's order, at least one item,
   any unrecognised line (such as a printed total) refuses the whole receipt.
5. **Is adding the same purchase or receipt twice a mistake?** Decided: not detected; each run adds one.
6. **May `"person": null` in `line-assign` mean "nobody"?** Decided: no, it is `invalid_input`; leave
   both fields out.
