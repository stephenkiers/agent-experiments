Tax and tip are built and committed (`d69a081`). The type check passes and all 74 tests pass, including the Postgres ones.

**What works now**
- `purchase-add` takes `tax` and `tip`, and a purchase prints `items`, `tax`, `tip` and `total`.
- `charge-set` changes either or both, and keeps the values it replaced. It answers `not_found` for an unknown id and `conflict` for an undone purchase.
- `totals` shares tax and tip in proportion to each person's and project's items, and the parts still add up to `total`.
- Search, count and duplicate detection use the new total.

**Decision for you: tip decimals**

Your product record P1 says a tip is kept and printed exactly as typed, such as `7.125`. The ticket's command rules say an amount with extra decimals is `invalid_input`.

I followed P1. A tip may have more decimals than the currency, and totals that include it show them; tax stays strict. I updated ADR 0002 to name this exception. If the ticket's rule should win, `tip` needs to refuse `7.125` and P1 needs changing.

**Other choices I made**, recorded in `QUESTIONS.md`:
- **Returns:** they give back no tax or tip, but the split follows what each person has left after returns. If everything is returned, the original items set the split.
- **Setting shares by hand:** P1 says a person can set someone's share of tax or tip. The ticket has no command for that, so I didn't build it.

**An existing problem I left alone:** P2 says a purchase removed as a duplicate can always be fetched by its id. ADR 0016 and the current code return `not_found` for it instead. It's outside this ticket, so decide whether you want it fixed separately.