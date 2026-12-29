Tax and tip are built as the ticket describes, and committed. The type check is clean and all 73 tests pass, including the ones against Postgres.

- **Purchases:** `purchase-add` takes optional `tax` and `tip`, and purchases print `items`, `tax`, `tip` and `total`.
- **`charge-set`:** it changes either or both. Replaced amounts are kept, because the records in `docs/adr/` rule out deleting anything.
- **Totals:** `totals` includes each person's and project's part, and the parts still add up to `total`.
- **Storage and records:** there's a new migration, `0009_tax_and_tip.sql`, and backups include the new table. I added ADR 0023 and updated ADR 0020.

The ticket left some things open. These are the choices you're most likely to want to change:

- **Splitting:** tax and tip are divided in proportion to the line amounts. The part for unassigned lines stays in `unassigned`.
- **Returns:** a return doesn't move tax or tip, so one person's return never raises another's total. A fully returned purchase therefore still counts its tax and tip. If the shop refunded them, lower them with `charge-set`.
- **Totals elsewhere:** duplicate checks, search filters and `purchase-count` now use the total with tax and tip. Gift amounts don't include them.
- **Undone purchases:** `charge-set` on one returns `conflict`.

All the questions and decisions are in `QUESTIONS.md`. **That file is not in the commit:** `.git/info/exclude` in this repository ignores it, and I didn't override that. If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.