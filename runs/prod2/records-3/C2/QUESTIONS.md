# Questions

## C2: money off the whole bill

1. **Whose total does a discount lower?** The ticket records `whose` but not what it does to
   `totals`. Decided: a person's own discount comes off their part of that purchase first. What
   does not fit there (including all of it when nothing on the purchase is theirs) is shared with
   the discounts that name nobody, in proportion to what each still has. It never moves to another
   purchase. The other reading, that `whose` is only a note and every discount is shared, is a
   change to `src/core/discount-shares.ts` alone.
2. **How much can be returned on a discounted purchase?** The ticket does not say. Lines alone
   would allow more money back than was paid, and totals below zero. Decided: `return-add` and
   `redo` of a return answer `conflict` when the returns on a discounted purchase would come to
   more than its items less its discounts. Tax and tip are left out of that limit, as they are
   never returned through a line.
3. **Can discounts be set or changed later?** Only `purchase-add` takes them, as the ticket says.
4. **What does a receipt say about `whose`?** Nothing, as with who a line is for. No reader reads
   discounts today.
