# Questions

## C4 asks for `owes` and `settle`, which product record P6 rules out

The ticket asks for `owes` (who owes whom, netted) and `settle` (recording a payback).
`docs/product/0006-portions-not-debts.md` says: "Who owes whom, paying back and settling up are not
part of it." A ticket does not overrule that record, so neither command was built (both answer
`unknown_command`) and the record is unchanged.

**For you to decide:** should the tool now track debts and paybacks? If so, P6 needs to be changed,
and `owes` and `settle` can then be built.

## Is recording who paid allowed under P6?

**Decided:** yes. `paid_by` on `purchase-add` was built. It is a fact about the purchase, and P6
names owing, paying back and settling up, not who paid. Nothing is worked out from it. If you meant
P6 to cover this too, `paid_by` should be taken out.
