# Questions

## Discounts (C2)

**Who does a discount count for in `totals`?** The ticket records `whose` but does not say what it
does. Decided: it comes off that person's part of that purchase first. Anything more than their
part (all of it, when they have nothing on the purchase) is shared by the others in proportion to
what they still pay, as is a discount with no `whose`. The other reading, that everyone shares
every coupon and `whose` is only a note, would change `src/core/discounts.ts` alone.

**What if a return leaves less to pay than the discounts took off?** For example, everything on a
discounted purchase is returned at its full line amount. Amounts have no sign, so decided: the
discount counts only as far as there is something left, and the purchase adds zero to `totals`,
never less. `return-add` accepts what it accepted before. Should it instead refuse a return of more
than was actually paid?

**What is printed for a discount with no `whose`?** `"whose": null`.
