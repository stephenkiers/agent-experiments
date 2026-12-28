# Questions and decisions

## T9: currencies and their decimals

- **A yen or won amount stored earlier with a fraction (`"12.50"` in `JPY`): how is it shown?** The
  ticket says stored amounts keep their value, and also that `JPY` prints no decimals. Keeping the
  value won: it, and any sum that still has a fraction, prints with two decimals. Nothing is rounded.
- **What can be done with such a line?** Only whole yen can be typed. A return takes at most the whole
  part, so the fraction cannot be returned. A split by `share`, `percent` or `quantity` gives the
  fraction to the parts in order after the whole yen; a split by `amount` cannot add up to it and is
  `invalid_input`. Use one of the other methods or `line-assign`.
- **`line-split` by `amount` and `return-add` on a line that does not exist: what if the decimals suit
  only some currencies?** The currency is known only from the line, so an amount with 0, 2 or 3
  decimals gives `not_found` there. Anything else is still `invalid_input`.
- **How large may `min_total` and `max_total` be?** Raised to `999999999999.999`, so that the largest
  dinar total can be searched for. Values just above the old limit of `999999999990.00` are now
  accepted.
- **Is a backup made before this change restorable?** Not directly, as before (ADR 0017): restore it
  with the version that made it, then run `migrate`.
