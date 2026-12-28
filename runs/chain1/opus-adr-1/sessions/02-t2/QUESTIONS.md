# Questions

## T2: split a line

- **Should the commands show how a line was split?** A share is stored with the way it was split, the
  value given, and why it holds a leftover cent (ADR 0006), but the ticket lists only the owner and
  the amount in `shares`. Decided: store it, and print only what the ticket lists. A later ticket can
  add output fields without changing what is stored.
- **May a part be `"0.00"` when splitting by `amount`?** The ticket asks only for an amount, and
  `"0.00"` is one. Decided: yes; the share is kept and printed as `"0.00"`.
- **What comes first when the values do not fit the line and a person does not exist?** Decided:
  `invalid_input`, as everywhere else (ADR 0011). A line that does not exist is `not_found` before
  its quantity or amount can be compared.
