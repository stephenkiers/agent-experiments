# Questions

## C2: money off the whole bill

1. **A coupon worth more than its owner's part of the bill** (or whose owner has nothing on it).
   P4 says their part goes down by it and nobody else's does, but an amount cannot be negative and
   the parts must add up to the total. Decided: their part goes to zero; the rest comes off what is
   unassigned, and only if that is not enough, off the others in proportion. In that last case
   someone else's part does go down, which P4 does not provide for. Should it be refused instead, or
   handled another way?
2. **A discount with no `whose`.** Decided: it is divided over every part of the bill, unassigned
   included, in proportion to what each has.
3. **Returns on a discounted purchase.** A return gives back the full line amount, so returns plus
   discounts can exceed what was paid. Decided: `totals` then counts the purchase as zero, not less.
   Should a return instead be reduced by its part of the discount?
4. **Giving a discount to someone else.** P4 says this is possible; the ticket names no command.
   Decided: added `discount-assign {"discount":"<id>","person":"<id>"}`. Leaving out `person` makes
   it nobody's. It cannot be given to a project.
