Tax and tip now work as the ticket asks, and it's committed. The type check passes, and all 72 tests passed with none skipped, including the Postgres ones. I removed the test purchase I made while checking, so your database is empty again.

- **Purchases:** `purchase-add` takes optional `tax` and `tip`, and every purchase prints `items`, `tax`, `tip` and `total`.
- **`charge-set`:** it sets either or both, and keeps the values it replaced. On an undone purchase it answers `conflict`.
- **`totals`:** each purchase's tax and tip are shared in proportion to item amounts. Unassigned items carry their part too, so everything still adds up.
- **Records:** I added ADR 0023 and updated ADR 0020.

**For you to decide** (all in `QUESTIONS.md`):

1. **The tax-and-tip product record contradicts itself.** It says to share in proportion to items, but its example splits 12.00 as 6.00 each for Sam (30.00 of items) and Riley (10.00). In proportion that is 9.00 and 3.00. I built the proportional rule, so please check which you meant.
2. **Setting a person's share by hand isn't built.** The same record says people can do this, but the ticket gives no command for it. It probably needs its own ticket.
3. **Removed duplicates:** a product record says they can always be fetched by id, but ADR 0016 and the current code say `not_found`. I left that as it was.
4. **Returns:** they don't change who carries tax and tip, so someone who returns everything still carries their part. Say if a return should take some of it off.

`QUESTIONS.md` also lists a possible clash about undone purchases and my smaller choices, such as rounding and `charge-set` with neither amount.