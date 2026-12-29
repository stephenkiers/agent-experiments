# Questions and what was decided

## Tax and tip (S1)

1. **Setting a person's share of tax or tip by hand.** The product record P1 says a person can do
   this afterwards. The ticket gives no command for it, so it is not built. Should a later ticket
   add one, and what should it look like?
2. **Returns.** Does returning an item move its part of the tax and tip? Decided: no. A return takes
   off the amount given on the line and nothing else, and the parts follow the items as bought.
3. **Items that are all zero** on a purchase with tax or tip: both are counted as `unassigned`.
4. **`charge-set` with neither `tax` nor `tip`** is `invalid_input`.
5. **`charge-set` on an undone purchase** is `conflict` (product record P3). On a purchase removed
   as a duplicate it is `not_found`, as other commands answer today (ADR 0016).
6. **`total` elsewhere.** `purchase-search` bounds, `purchase-count` and the duplicate check use the
   new total, tax and tip included. The duplicate flag is still set only when a purchase is added.
7. **Gifts** (`gift-year`, `gift-person`) still count item amounts only, without tax or tip.
8. **Receipts.** The two receipt layouts carry no tax or tip, so those purchases get zero; use
   `charge-set`.

## Found on the way, not changed

- **Removed duplicates cannot be fetched.** The product record P2 says a purchase removed as a
  duplicate can always be fetched by its id and says that it is a duplicate. ADR 0016 and the code
  make its id unknown to every command, so `purchase-get` answers `not_found`. This ticket does not
  touch it. Which one should hold?
