The ticket is built and committed (`49f82ed`). The type check passes and all 71 tests pass, including the Postgres ones.

**What changed**
- `purchase-add` takes `tax` and `tip`. Purchases print `items`, `tax`, `tip` and `total`.
- `charge-set` sets either or both, and keeps the values it replaced.
- `totals` shares tax and tip between people and projects in proportion to their item amounts (`src/core/charges.ts`).
- Search bounds, counts and duplicate detection use the new `total`.
- There's a new migration (`0009`) and a new record (ADR 0023), and ADR 0020 now covers `charge-set`.

**Decisions to check** (these and the smaller ones are in `QUESTIONS.md`)
- **Unassigned items take no part of tax or tip.** With 10.00 for Ana, 10.00 for nobody and 2.00 tax, Ana gets all 2.00. That follows your product record P1, which shares it "between the people and projects" on the purchase.
- **Returns don't move tax or tip.** Someone who returns everything still carries their part.
- **`charge-set` is refused in two cases:** with neither amount (`invalid_input`), and on an undone purchase (`conflict`, per P3).

**Still open**
- **Setting shares by hand:** P1 says a person can set any tax or tip share by hand, but the ticket gives no command for it, so I didn't build one.
- **An existing conflict, left as it was:** P2 says a purchase removed as a duplicate can always be fetched by its id. Today `purchase-get` returns `not_found` for it, and ADR 0016 says that's intended. You'll need to decide which one is right.