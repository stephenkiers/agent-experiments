# Questions

## A discount larger than all its owner has

P4 says a discount lowers its owner's part and nobody else's. An amount has no sign (the command
contract), and `totals` must add up to `total`. A person who brings a 5.00 coupon and has only 2.00
of their own, on all bills in that currency, cannot have all three.

**Decided:** P4 holds whenever it can: the discount comes off the owner's parts, on other bills too.
Only what is left when their total reaches zero comes off the other totals, in proportion to each.
**This departs from P4 in that case.** Is that right, or should totals be allowed to go below zero,
or should such a discount be refused?

## A discount that is nobody's

P4 speaks of a coupon that is someone's. **Decided:** one without `whose` is shared by item amounts,
like tax and tip, what is for nobody taking its part. Taking it all from `unassigned` would often
put that below zero.

## Giving a discount to someone else

The ticket names no command, but P4 says it can be done. **Decided:** `discount-assign` takes
`{"discount":"<id>","person":"<id>"}`; without `person` it becomes nobody's. It takes no project,
as `whose` is a person. It prints the discount.

## Returns on a discounted bill

A return is still limited by the line's amount, not by what was paid after discounts, and
`return-add` accepts what it did before. **Decided:** in `totals` a bill never counts below zero.
Should a return instead be limited to what was paid?
