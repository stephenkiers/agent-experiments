# Questions

## C2: money off the whole bill

1. **Who gets the benefit of a discount in `totals`?** The ticket records who brought it but does
   not say. Decided: it comes off that person's part of the purchase first. Anything over their part,
   and any discount with no `whose`, is shared in proportion to line amounts. A person with nothing
   on the purchase therefore gets none of their own coupon's value. The other reading is that `whose`
   is only a note and every discount is shared by all.
2. **Returns on a discounted purchase.** Line returns can add up to more than was paid, which would
   make totals negative. Decided: `return-add`, `redo` of a return, and a `charge-set` that lowers
   tax or tip answer `conflict` when returns would exceed the purchase's total. So a fully returned
   line may be refused. A return still comes off the line's own people at the amount entered.
3. **A discount with no `whose`** is printed as `"whose": null`. An amount of zero is accepted.
4. **Gifts** show the line amount less returns, not reduced by any discount.
