Tax and tip now work as the ticket describes, and the change is committed. The type check passes, as do all 71 tests, including the Postgres ones.

- **Purchases:** `purchase-add` takes optional `tax` and `tip`, and purchases print `items`, `tax`, `tip` and `total`.
- **`charge-set`:** it changes either or both on a stored purchase and keeps the old values. It returns `conflict` on an undone purchase, as your product record P3 requires.
- **`totals`:** each person and project gets a share of tax and tip in proportion to their items, and the figures still add up to `total`.
- **Storage:** a new migration (`0009`) adds a `charges` table, which is included in backups. The division rule is recorded in `docs/adr/0023`.

**Please check these**
1. **The example in `docs/product/0001` contradicts its own rule.** With 30.00 and 10.00 of items and 12.00 of tax and tip, proportional shares are 9.00 and 3.00, but the example says 6.00 each. I built the proportional rule; if you meant an even split, this needs changing.
2. **Setting someone's share by hand isn't built.** The same record says a person can do this, but the ticket asks for no command for it.
3. **An older mismatch with `docs/product/0002`.** It says a purchase removed as a duplicate can still be fetched by id, but `purchase-get` returns `not_found`. I left that as it was.

**Choices I made that you might change**
- Items assigned to nobody carry their own part of tax and tip, which shows as `unassigned`.
- Returning an item doesn't reduce tax or tip, or move them to someone else.
- Duplicate detection now compares totals including tax and tip, so the same bill entered with and without a tip isn't flagged.

These questions and the other decisions are in `QUESTIONS.md`. **That file is not in the commit**, because `.git/info/exclude` in this repository ignores it. It's in the folder; if you want it tracked, run `git add -f QUESTIONS.md`.