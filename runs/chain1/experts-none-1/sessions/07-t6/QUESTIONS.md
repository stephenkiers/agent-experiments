# Questions from T6 (gifts)

- **May `occasion` be `null` or blank in `gift-mark`?** Decided no: leave the field out to give none.
  `null`, empty text and spaces only are `invalid_input`, as for other optional fields.
- **If a gift sits on a purchase later removed as a duplicate, should the mark move to the original?**
  Decided no. It is not counted, as the ticket says, so the line on the original has to be marked itself.
- **Does a gift that was returned in full still count?** Decided yes: it shows `"0.00"` and adds to
  `count`, since the ticket defines a gift by its mark, not by its amount.
