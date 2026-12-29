# Questions

## X1: tax and tip

### Needs your decision: equal or proportional sharing?

The ticket says tax and tip are "shared equally between the people and projects that have a share in
the purchase, whatever each one's items came to". `docs/product/0001` says they are shared "in
proportion to the item amounts that are theirs". A ticket does not overrule a record there.

**Decided:** equal sharing is not built and the record is unchanged. `totals` shares tax and tip in
proportion, as the record says. If you want equal sharing, change the record; the change in the code
is then in `chargeShares` in `src/core/charges.ts`, and ADR 0023. Nothing stored would change, but
totals of purchases already stored would.

### Setting a share of tax or tip by hand

The same record says a person can set any such share by hand afterwards. This ticket gives no command
for that. **Decided:** not built. Should a later ticket add it?

### Smaller choices

- **Lines for nobody.** They take no part of tax and tip: all of it goes to the people and projects on
  the purchase. When there are none, or all their item amounts are zero, it is `unassigned`.
- **Returns.** Tax and tip stay as entered, and the proportion uses amounts before returns, so someone
  who returned everything still carries their part. Should a return give back some tax?
- **Rounding.** Tax and tip are divided as one sum. Leftover units go in the order the people and
  projects first appear on the lines.
- **Total elsewhere.** `purchase-search` bounds, `purchase-count` and duplicate detection use the new
  total. `charge-set` does not re-check for duplicates, as the check is made when a purchase is added.
- **`charge-set` with neither amount** is `invalid_input`. On an undone purchase it is `conflict`.
