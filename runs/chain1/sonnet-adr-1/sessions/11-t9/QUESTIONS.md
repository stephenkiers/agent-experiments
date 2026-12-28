# T9: decimals per currency

## An old amount that is finer than its currency now allows

Before this change `JPY` and `KRW` amounts had two decimals, so a stored amount or share can be
something like 33.34 yen (`"100.00"` split three ways did that). The ticket says both that stored
amounts keep their value and that yen are printed with no decimals.

**Decided:** keep the value. Such an amount is printed with the decimals it needs (`"33.34"`), and
is never rounded, so shares still add up to their line. Whole ones print as `"100"`. The catch: a
fraction cannot be typed any more, so it cannot be returned on its own, and a line such as 12.50
yen cannot be split by amount. If whole yen matter more than the old value, a migration would have
to round, and someone should say how.

## A receipt that was already waiting

A receipt kept while its reader was down is only text. If it was written as `1200.00 JPY`, or
`1.25 KWD`, `receipt-retry` now reads it under the new rule and reports it in `failed`.

**Decided:** leave it so; the ticket says every amount read has the decimals of its currency. The
receipt's text stays stored, with why it failed.
