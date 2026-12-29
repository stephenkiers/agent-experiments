# Questions

## C4 asks for `owes` and `settle`, which P6 rules out

`docs/product/0006-portions-not-debts.md` says: "Who owes whom, paying back and settling up are not
part of it." A ticket does not overrule that record, so `owes` and `settle` are not built (both
answer `unknown_command`) and the record is unchanged.

**For you to decide:** should the tool now track debts? If so, change P6, and `owes` and `settle`
can be built.

## Decisions taken on what was built

- **Is `paid_by` itself ruled out by P6?** Decided no. It records who paid a bill, and P6 names
  only owing, paying back and settling up. If it was meant to be out too, it should be removed.
- **Can `paid_by` be changed after `purchase-add`?** No; the ticket asks for no command to do it.
- **Does `receipt-read` take `paid_by`?** No; the ticket names only `purchase-add`.
- **What prints when nobody was named?** `"paid_by": null`. Sending `null` in is `invalid_input`,
  as for other optional ids.
