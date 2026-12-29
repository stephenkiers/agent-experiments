# Questions for the person

## Clash: a tip finer than its currency

The ticket makes `tip` an amount in the purchase's currency, and the command contract says an amount
with other decimals is `invalid_input`. Product record 0001 says a tip such as 7.125 is taken, kept
and printed as typed.

**Decided:** the record wins. The refusal the ticket implies was not built for tips. So a USD tip of
`"7.125"` is accepted and printed as `"7.125"`, and `items`/`total`/`totals` amounts that include it
show three decimals where needed (also a person's part, when the sub-cent leftover lands on them).
ADR 0002 now says so. Tax still needs exactly the currency's decimals, and so does a tip with fewer
decimals than the currency (`"7.5"` in USD is refused).

**For you:** is that right, or should a finer tip be refused after all (then change record 0001)?

## Not fully met: a tip with more than three decimals

12.5% of 57.01 is 7.12625. Record 0001 says a tip is taken as typed, but ADR 0002 holds every amount
as a whole number of thousandths. **Decided:** more than three decimals is `invalid_input`; nothing
is rounded. Taking them means changing how the core holds money. Do you want that?

## Not built: setting one person's part of tax or tip by hand

Record 0001 says a person can set any such share by hand. This ticket gives no command for it, so
only the proportional division exists. It needs a ticket.

## Choices the ticket left open

- **Returns** move no tax or tip: the proportion uses the item amounts before returns. Should a
  returned item take its part of the tax off?
- **Items all zero** with a tax or tip: it is `unassigned`.
- **Duplicates** are compared by the new total, tax and tip included. A copy entered without the tip
  is therefore not flagged, and `charge-set` does not check again.
- **`charge-set`** with neither `tax` nor `tip` is `invalid_input`. On an undone purchase it is
  `conflict` (product record 0003). On a removed duplicate it is `not_found` (ADR 0016).

## Seen while working, not changed

Product record 0002 says a removed duplicate can always be fetched by its id. ADR 0016 and the code
make its id unknown to `purchase-get`. This is outside this ticket; which is right?
