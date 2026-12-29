Tax and tip are built and committed. The type check passes and all 72 tests pass, including the ones that run against Postgres.

- `purchase-add` takes `tax` and `tip`, and every purchase prints `items`, `tax`, `tip` and `total`.
- `charge-set` changes either or both. It keeps the values it replaced, and refuses an undone purchase.
- `totals` shares tax and tip in proportion to each person's and project's items, with unassigned items taking their share too.
- The new data is included in backups, and ADR 0023 records how the sharing works.

**Two record conflicts need your decision** (details in `QUESTIONS.md`):

1. **Tip decimals.** Your product record P1 says a tip is kept as typed, such as `7.125`. ADR 0002 and the command contract require exactly the currency's decimals. I followed P1, for tips only, up to 20 decimals (my own limit). The catch is that a USD `total` can then show more than two decimals, such as `57.125`.
2. **Removed duplicates (already there before this ticket).** P2 says a purchase removed as a duplicate can still be fetched by its id. ADR 0016 says it can't, and the code follows ADR 0016, so P2 isn't met today. I left it unchanged.

**Choices to check**, also in `QUESTIONS.md`:

- **Returns:** tax and tip are never refunded. Their split follows what's left of each item after returns.
- **Setting shares by hand:** P1 says a person can do this, but the ticket asked for no command for it, so there isn't one.
- **Other totals:** purchase search, purchase count and the duplicate check now use the total including tax and tip.
- **Gifts:** gift amounts still exclude tax and tip.