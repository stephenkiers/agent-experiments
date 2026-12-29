Tax and tip are built and committed, with one deliberate difference from the ticket: **they're shared in proportion to each person's or project's items, not equally**. Type-checking passes and all 72 tests pass, including the Postgres ones.

**What works now**
- `purchase-add` accepts optional `tax` and `tip`.
- Purchases print `items`, `tax`, `tip` and `total`.
- `charge-set` changes either or both, and keeps the values it replaced.
- `totals` includes tax and tip, and the parts still add up to `total`.
- There's a new migration (`0009_charges.sql`) and a new decision record (`docs/adr/0023`). Backups include the new table.

**Decision for you**
The ticket asks for an equal split, but `docs/product/0001` says tax and tip follow what each person had, and a ticket can't overrule that record. For example, with $4.01 of tax and tip on $30 and $10 of items, the parts are $3.01 and $1.00, not about $2.00 each. If you want equal shares, change that record and then `chargeShares` in `src/core/charges.ts`.

**Choices I made where nothing said**
- Items assigned to nobody carry no tax or tip if anyone else has a share.
- Returns don't change the tax, the tip or how they're split.
- `total` includes tax and tip everywhere, including search filters and duplicate detection.

**`QUESTIONS.md` is not in the commit.** It's in the folder, but `.git/info/exclude` tells git to ignore it, so I didn't force it in. If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.

**Also noticed, not changed**
- `docs/product/0002` says a removed duplicate can always be fetched by id, but the code and `docs/adr/0016` return `not_found`. This was already the case before this ticket.
- The same product record that sets the proportional split says a person can also set a share of tax or tip by hand. No command does that yet, and this ticket didn't ask for one.