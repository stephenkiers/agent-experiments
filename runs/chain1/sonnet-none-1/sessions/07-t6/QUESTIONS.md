# Questions, and what was decided

## Gifts

- **May `occasion` be blank or `null`?** Both are `invalid_input`; leave the field out for no
  occasion. This is how other optional fields and other free text are treated.
- **Is a gift that was returned in full still a gift?** Yes. It is listed with `"0.00"` and counts
  towards `count`, since the ticket only says to take returns off the amount.
- **Are purchases that are possible duplicates, not yet resolved, counted?** Yes, as `totals` counts
  them. Only removing one takes its lines out.
- **Does the date of a return matter?** No. A return comes off the gift in the year of the purchase,
  whenever it happened.
