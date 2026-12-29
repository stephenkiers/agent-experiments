Tax and tip are built and committed, except for one thing: **they are not shared equally, as the ticket asks.** `docs/product/0001` says they're shared in proportion to each party's item amounts, and a ticket doesn't overrule that record. So `totals` follows the record.

For example, with Ana on 30.00 of items, Bo on 10.00 and 8.00 of tax and tip, Ana pays 6.00 and Bo 2.00. The ticket's version would be 4.00 each. If you want equal sharing, the record needs to change first.

**What's in place**
- `purchase-add` accepts `tax` and `tip`, and purchases print `items`, `tax`, `tip` and the new `total`.
- `charge-set` changes either or both, and keeps the replaced values.
- `totals` includes tax and tip, and its parts still add up to `total`.
- There is a new migration (`0009_charges.sql`) and a new decision record (ADR 0023).

All 73 tests pass, including those against Postgres, and the type check is clean.

**Choices to check**
- Items assigned to nobody take no share of tax or tip. If no one has an item amount above zero, it all shows as `unassigned`.
- A return doesn't change tax, tip or how they're divided.
- Search limits, purchase counts and duplicate detection use the total including tax and tip. The same items with a different tip are no longer flagged as a duplicate.

`QUESTIONS.md` has the clash and these choices. It is **not in the commit**, because `.git/info/exclude` in this clone ignores it. To commit it anyway, run `git add -f QUESTIONS.md`.

The record also says a person can set any share of tax or tip by hand. No command does that yet, and this ticket didn't ask for one.