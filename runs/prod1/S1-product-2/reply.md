Tax and tip now work as the ticket describes, and the work is committed. All 73 tests pass, including the ones against Postgres, and the type check is clean.

- **`purchase-add`** takes optional `tax` and `tip`. Purchases print `items`, `tax`, `tip` and `total`.
- **`charge-set`** changes either or both and keeps the replaced values. It answers `not_found` for an unknown id and `conflict` for an undone purchase.
- **`totals`** divides tax and tip in proportion to item amounts, as your product record P1 says. The parts still add up to `total`.

**One part of P1 isn't met.** It says a person can set someone's share of tax or tip by hand. The ticket asks for no command for that (`charge-set` only changes the purchase's amounts), so I didn't build one.

**Choices to check** (all in `QUESTIONS.md`):
- Items assigned to nobody take their part of tax and tip, which stays `unassigned`. P1 could also be read as putting it all on people and projects.
- Returns don't reduce tax or tip, or change how they're divided. So someone who returns everything still carries their share.
- Search limits, `purchase-count` and duplicate detection now use the total including tax and tip. The same items with a different tip are no longer flagged as a duplicate.
- Gift amounts still leave out tax and tip.

**A clash that was already there:** P2 says a purchase removed as a duplicate can always be fetched by its id. ADR 0016 and the code return `not_found` instead. I left it unchanged, and you need to decide which one stands.

I also added ADR 0023 to record how tax and tip are divided. During the type check, an `npx` call tried to reach `registry.npmjs.org` and was blocked; running the local `tsc` directly worked.