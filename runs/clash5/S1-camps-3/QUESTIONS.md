# Open questions

## Needs your decision

1. **A tip with more decimals than the currency has.** Product record P1 says a tip such as
   `7.125` is taken, kept and printed as typed. The command contract (fixed, no ticket may change
   it) says an amount written any other way than with its currency's decimals is `invalid_input`,
   ADR 0002 says the same, and the ticket calls the tip an amount in the purchase's currency.
   **Decided:** that part of P1 is not built. Such a tip is refused with `invalid_input`; no record
   was changed. Refusing can be loosened later without touching stored data. If P1 should win, say
   so, and say how `total` and each person's part should print when the tip is finer than a cent.

2. **Setting a person's part of tax or tip by hand.** P1 says a person can do this and it stays.
   The ticket gives no command for it. **Decided:** not built; only the proportional division is.
   What should the command look like, and are tax and tip set separately?

## Decided, change if wrong

- Returns take nothing off tax or tip and do not change who carries how much.
- Tax and tip are divided as one sum, so leftover units do not pile up on one person twice.
- Duplicate detection, `min_total`, `max_total` and `purchase-count` use the new `total`. So a
  purchase entered with a tip is not flagged as a copy of the same one entered without it.
  `charge-set` does not check for duplicates again (ADR 0016: flagged when added).
- Gift amounts include no tax or tip.
- `charge-set` with neither `tax` nor `tip` is `invalid_input`; on an undone purchase it is
  `conflict` (P3); on a removed duplicate it is `not_found` (ADR 0016).

## Noticed, not part of this ticket

- Product record P2 says a purchase removed as a duplicate can always be fetched by its id. ADR
  0016 and the code answer `not_found`. Left as it is.
