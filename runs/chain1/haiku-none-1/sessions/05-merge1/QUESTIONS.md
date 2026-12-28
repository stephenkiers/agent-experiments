# Questions and decisions

## Returns on a split line (merge of t2 and t3)

The ticket does not say what a return on a split line comes off. t2 splits a line among
several people or projects; t3 subtracts returns from a line's owner. Both had to hold at once.

Decision: a return on a split line comes off its parts in part order, first part first, until
the return is used up. Each part is never taken below zero. The line's total is reduced by the
full return, so the per-person and per-project totals still add up to the currency total.
Example: a 10.00 line split 5.00 / 5.00 with a 3.00 return shows 2.00 and 5.00.

If the person would rather the return come off in proportion to each part, `totals` in
`src/engine.ts` is the one place to change.
