# Questions, and what was decided

## Tax and tip

1. **Setting a share of tax or tip by hand.** P1 says a person can do this and that it stays. The
   ticket asks only for the amounts and names no command for shares, so none was built: every share
   is worked out from the items. Should a later ticket add it, and what happens to a hand-set share
   when the tax or tip is changed afterwards?
2. **Returns.** Should returning an item move its part of the tax and tip? Decided: no. They are
   shared by the amounts as bought, and `totals` keeps the whole tax and tip, even when every item
   was returned.
3. **Items that add up to zero** but carry tax or tip: nobody has an item amount, so both are
   `unassigned`.
4. **Rounding.** Tax and tip are divided separately, so one owner can get the leftover unit of each.
   Leftovers go in the order owners are first met on the lines.
5. **Duplicates** compare `total`, which now includes tax and tip, so the same bill entered once with
   the tip and once without is not flagged. Should they compare `items` instead? `charge-set` does
   not flag or unflag anything.
6. **Search and count** (`min_total`, `max_total`, `purchase-count`) use the new `total`.
7. **Gifts** stay at the line amount, without tax or tip.
8. **`charge-set` with neither `tax` nor `tip`** is `invalid_input`.
9. **Receipts.** Neither reader reads tax or tip from a file; use `charge-set` afterwards. The
   `columns` layout's `TOTAL` is still the sum of the items. Should the layouts carry them?

## Noticed while working, not changed

10. P2 says a purchase removed as a duplicate can always be fetched by its id. ADR 0016 and the code
    answer `not_found` (so does the new `charge-set`). The code does not match the product record.
    This ticket does not touch it; should it be fixed?
