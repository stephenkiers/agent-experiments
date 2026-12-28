# Questions

What the tickets left open, and what was decided meanwhile.

## T6: gifts

- **Does a gift that was returned in full still count?** The ticket takes returns off the amount but
  says nothing about a gift with nothing left. Decided: it stays in the list with `"amount":"0.00"` and
  is counted, until someone runs `gift-unmark`.
- **May `occasion` be given as `null` or as blank text?** Decided: no, both are `invalid_input`, as with
  the other optional fields and texts. Leave the field out when there is no occasion.
- **Does a purchase that looks like a duplicate, but is not settled yet, count?** Decided: yes, as in
  `totals`. It stops counting once it is removed with `duplicate-resolve`.
