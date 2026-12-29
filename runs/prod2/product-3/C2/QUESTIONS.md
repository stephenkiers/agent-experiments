# Questions, and what was decided

## Giving a discount to someone else

Product record P4 says a coupon or reward "can be given to someone else afterwards", like a line.
The ticket asks for no command that does it, and none was added, so **this part of P4 is not built
yet**: `whose` can only be set by `purchase-add`. Should a later ticket add it (for example a
`discount-assign` command)?

## A discount with no `whose`

Decided: everyone on the bill shares it, in proportion to what each has, items for nobody included.

## A discount bigger than its bringer's part

For example, Ana's part is 5.00 and Ana brought an 8.00 coupon, or Ana has nothing on the bill.
P4 says nobody else's part goes down, but a part cannot be negative and the totals must add up.
Decided: Ana's part goes to zero and the rest is shared by the others, in proportion to what each
has. The other choices were to refuse the purchase, or to allow negative parts.

## Returns on a bill with a discount

`purchase-add` of 10.00 with a 4.00 discount, then a return of 10.00, would leave a total of -4.00.
Decided: `totals` counts a discount only as far as something is left of the bill, so it shows 0.00.
`return-add` is unchanged and still accepts up to the line amount. The purchase's own `total`
does not count returns, as before.
