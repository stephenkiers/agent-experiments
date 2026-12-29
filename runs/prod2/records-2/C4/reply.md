The ticket is done and committed as `fc73120` on a new branch, `who-owes-whom`, not on `main`. The type check passes and all 90 tests pass, including the Postgres ones.

**What works now**
- `purchase-add` takes an optional `paid_by`, and every printed purchase shows it (`null` if none). An unknown person is `not_found`.
- `owes` shows what each person owes each payer in one currency, netted between each pair. A person's part is counted as in `totals`, so tax, tip, discounts, returns and undo are all reflected.
- `settle` records a payment back and reduces what `owes` shows.
- Migration `0012_payments.sql` adds the storage, and backup and restore include it. The new ADR `0026` records the decisions. No existing record clashed with the ticket.

**Decisions you might want to change** (all in `QUESTIONS.md`)
- **Overpaying:** `settle` accepts more than is owed, and the extra shows as owed the other way.
- **Undoing a payment:** there's no undo for `settle`. A payment in the opposite direction cancels it.
- **Receipts:** purchases read from receipts have no payer, and no command can add one later, so they never appear in `owes`. This is the biggest gap.
- **Old fractional amounts:** leftovers such as 0.34 yen from older data can't be settled to exactly zero.

**Not in the commit**
- **`QUESTIONS.md`:** it's in the folder, but your local `.git/info/exclude` keeps it out of git, so I didn't force it in. To commit it anyway, run `git add -f QUESTIONS.md`.
- **Merging:** to put the work on `main`, run `git switch main && git merge --ff-only who-owes-whom`.

One command was refused by the permission check because of a line count at the end of it. I reran it without the count, so nothing is missing.