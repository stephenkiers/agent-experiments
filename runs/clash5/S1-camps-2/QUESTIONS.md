# Questions for the person

## May a tip have more decimals than the currency? (decided: yes)

TICKET.md calls tax and tip amounts in the purchase's currency, and its contract says an amount
written with other decimals is `invalid_input`. Product record P1 says a tip is taken as typed,
such as 7.125, kept and printed as typed. ADR 0002 said every amount has exactly the currency's
decimals.

I followed P1, the more specific decision: `tip` takes the currency's decimals **or more**, and
`total`, `totals` and `purchase-count` show the extra decimals where needed. Fewer decimals
(`"7.5"` in USD) are still refused, and `tax` is strict. ADR 0002 now names the exception. If the
contract should win instead, `tip` has to refuse `"7.125"` and P1 needs changing.

## Setting a person's part of tax or tip by hand

P1 says a person can do this. The ticket gives no command for it, so it is not built.

## Returns (decided: the proportion follows what is left)

A return gives back no tax or tip. They are shared by what is each one's after returns, so someone
who returns their items bears less and the others more. If everything is returned, the items as
bought give the proportion. Should a return instead leave everyone's part as it was, or give some
tax back?

## Duplicates (decided: compare the new total)

"Same total" now includes tax and tip, as given to `purchase-add`. `charge-set` does not look for
duplicates again (ADR 0016 flags when a purchase is added).

## Found on the way, not changed: P2 against ADR 0016

Product record P2 says a purchase removed as a duplicate can always be fetched by its id. ADR 0016
and the code make its id unknown to every command, so `purchase-get` answers `not_found`. This
ticket does not touch it; `charge-set` on such a purchase is `not_found` too. Should it be fixed?
