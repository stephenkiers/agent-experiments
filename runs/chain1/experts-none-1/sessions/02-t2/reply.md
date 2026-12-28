`line-split` is built as the ticket describes and committed as `425a421`. All 19 tests pass and the type check is clean.

- **Split methods:** `share`, `percent`, `quantity` and `amount` all work. Leftover cents go to the parts in the order given, so a line's shares always add up to its amount.
- **Failed splits:** every check runs before the old shares are removed, so the line stays as it was.
- **Existing commands:** `line-assign`, `purchase-get`, `purchase-list` and `totals` needed no behaviour changes to handle several shares; the new tests cover them.
- **Tests:** they include your five examples, very large values and parallel split and assign commands on one line.

I wrote three open questions and my decisions to `QUESTIONS.md`. It is **not in the commit**, because this repository's `.git/info/exclude` leaves it out, along with `TICKET.md` and `PLAN.md`, and I didn't override that. The decisions:

1. A part of an `amount` split may be `"0.00"`.
2. A `share` value can be at most 9007199254740991, the largest whole number certain to be read exactly from JSON.
3. Only the resulting cents are stored, not the split method or values. A later ticket that needs them won't have them for earlier splits.