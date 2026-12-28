# Questions

## Gifts

1. **Is a gift that was returned in full still a gift?** Decided: yes, until it is unmarked. It is
   listed with amount `"0.00"` and counts in `count`.
2. **Which year does a return made in a later year affect?** Decided: the year of the purchase. A
   gift's amount is its line amount less everything returned on that line, whenever that was.
3. **May `occasion` be blank or `null` in `gift-mark`?** Decided: no, both are `invalid_input`, as
   for other text and optional fields. Leave the field out to give no occasion.
4. **Are gifts counted on a purchase flagged as a possible duplicate but not yet resolved?**
   Decided: yes. Only a purchase that was removed is left out, as in `totals`.
