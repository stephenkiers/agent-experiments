# Questions

## T9: decimals per currency

**What should be printed for a stored amount that its currency cannot express?** Until now
`"12.50"` in `JPY` was accepted, and `"100.00"` in `JPY` split three ways was stored as 33.34,
33.33 and 33.33. The ticket says that stored amounts keep their value, and also that yen are printed
without decimals. For these amounts both cannot be true.
*Decided:* the value wins. Such an amount, and a total that includes one, is still printed with two
decimals (`"12.50"`), so nothing is silently rounded and the parts still add up. Everything else is
printed with exactly the decimals of its currency (`1200.00` yen is now `"1200"`). New input can no
longer make such amounts, except by dividing an old one or reading an old receipt (below).
Dividing an old line of 12.50 yen again goes down to 0.01. Dividing an old line of 100 yen again
gives whole yen. Splitting such a line `by` `amount`, or returning its last half yen, is not
possible, because the input must be whole yen.

**How is a receipt read that was already waiting for its reader before this change?** It may say
`1200.00` in `JPY`, which was right when it was handed in. A failed retry would throw it away.
*Decided:* receipts from before the change may have two decimals or the decimals of their currency.
Receipts handed in from now on must follow the new rule, also when they wait.

**Are returns from before the change split over the shares in the new unit?** That split is not
stored; `totals` works it out each time.
*Decided:* yes, so a person's `KWD` total after an old return can move by a few thousandths.
The stored amounts and the overall total do not change.

**Which error comes first when an amount does not fit the currency of a line that does not exist?**
Without the line, the currency is not known.
*Decided:* an amount that is wrong in every currency is `invalid_input`. Otherwise a missing line
is `not_found`.
