# Questions for the person

## C4 asks for `owes` and `settle`, which P6 rules out

`docs/product/0006-portions-not-debts.md` says: "Who owes whom, paying back and settling up are
not part of it." The ticket asks for `owes` (who owes whom) and `settle` (paying back).

**Decided:** neither command is built, so both answer `unknown_command`, and P6 is unchanged.

**For you to decide:** keep P6 and drop these two from the ticket, or change P6 and ask for them
again.

## Is `paid_by` covered by P6?

**Decided:** no. P6 names owing, paying back and settling up; noting who paid a bill is none of
these. `paid_by` is built, and nothing is worked out from it (ADR 0025). If you meant P6 to rule
it out too, it should be removed.

## Can the payer be set or changed later, or come with a receipt?

The ticket gives `paid_by` to `purchase-add` only.

**Decided:** no command changes it, and `receipt-read` takes no payer, so a purchase read from a
receipt has `paid_by` null.
