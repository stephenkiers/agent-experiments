# Questions

Nobody could answer while the work was done. Each entry says what was decided.

## Records that disagree (for you to decide; no record was changed)

### 1. A tip with more decimals than its currency

Product record P1 says a tip is taken, kept and printed as typed, such as 7.125. ADR 0002 says an
amount is read and printed with exactly its currency's decimals, and that the core holds whole
thousandths. The command contract says amounts have a fixed number of decimals, and the ticket
calls tip an amount in the purchase's currency.

Built: P1, for `tip` only. A tip may have more decimals than its currency (up to 20), never fewer,
and is printed as typed. `total` in a purchase, in `totals` (also `unassigned` and each person's and
project's `total`) and in `purchase-count` then has as many decimals as it takes to round nothing,
such as "57.125". `items` and `tax` are unchanged. A caller that expects exactly two decimals in a
USD `total` will see more. If you would rather keep the fixed decimals, P1 needs changing, and
tips already stored with more need a rule.

The limit of 20 decimals is mine; P1 names none.

### 2. A purchase removed as a duplicate (found on the way, not part of this ticket)

Product record P2 says such a purchase can always be fetched by its id and says that it is a
duplicate. ADR 0016 says its id is unknown to every command but `duplicate-resolve`. The code does
what ADR 0016 says. Built: left as it is, so `charge-set` on one is `not_found`. P2 is not met today.

## Open points

- **Returns.** Tax and tip follow the item amounts left after returns, and a return takes nothing
  off them. When everything was returned they follow the amounts as bought. Should a return give
  back part of the tax?
- **Setting a share of tax or tip by hand.** P1 says a person can, and that it stays. The ticket asks
  for no command for it, so none was built.
- **Leftover money.** It goes to the first on the purchase's lines; tax and tip are divided
  separately, so the same one can get both. Like returns, the result is worked out when read and
  not stored.
- **"Total" elsewhere.** `purchase-search` bounds, `purchase-count` and the duplicate check use the
  new total. `charge-set` does not check for duplicates again.
- **Gifts.** Gift amounts are still the item amounts, without tax or tip.
- **`charge-set` with neither `tax` nor `tip`** is `invalid_input`. On an undone purchase it is
  `conflict` (P3).
