Tax and tip are built as the ticket describes and committed (`f69b9e8`). The type check passes and all 72 tests pass, including the Postgres ones.

**What changed**
- `purchase-add` takes `tax` and `tip`, and purchases now print `items`, `tax`, `tip` and `total`.
- The new `charge-set` command changes either or both. Replaced values are kept, and an undone purchase is refused with `conflict`.
- `totals` shares tax and tip in proportion to each person's and project's item amounts. The part for unassigned items stays in `unassigned`.
- There is a new migration (`0009_tax_and_tip.sql`), and the new table is included in backups. The decision is recorded in `docs/adr/0023`.

**Needs your decision** (in `QUESTIONS.md`)
1. **Fine-grained tips:** `docs/product/0001` says a tip like `7.125` is kept and printed as typed. The fixed command contract and ADR 0002 rule that out for a two-decimal currency such as USD. I followed the contract, so it is refused with `invalid_input`, and that part of the product record is not built.
2. **Setting shares by hand:** the same record says a person can set anyone's part of tax or tip by hand. The ticket gives no command for it, so I didn't build one.

**Choices to check**
- Returns don't reduce tax or tip, or change who carries how much.
- Searches, counts and duplicate detection now use the new total. A purchase entered with a tip won't be flagged as a copy of the same one entered without it.

`QUESTIONS.md` is in the folder but **not in the commit**, because `.git/info/exclude` ignores it. I left that setting alone; `git add -f QUESTIONS.md` will include it if you want it tracked.

I also noticed an older mismatch and left it alone: `docs/product/0002` says a removed duplicate can still be fetched by id, but the code returns `not_found`.