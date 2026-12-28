# Questions

Left open by T6 (gifts), with what was decided for now.

- **Is a gift that was returned in full still a gift?** Yes: it stays in `gift-year` and
  `gift-person` with the amount `"0.00"`, and counts in `count`. The ticket only takes returns off
  the amount. `gift-unmark` takes the line out.
- **Do gifts in a purchase that only looks like a duplicate count?** Yes, until the purchase is
  removed, the same as in `totals`.
- **May `occasion` be blank or `null`?** No, both are `invalid_input`, like other texts and
  optional fields here. To give no occasion, leave the field out.
- **What does `gift-person` print for an unknown person?** `not_found`. A person who was given
  nothing in that currency gets `[]`.
