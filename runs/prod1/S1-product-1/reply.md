Tax and tip are built and committed (`0618209`). The type check passes and all 72 tests pass, including the Postgres ones.

- **Purchases:** `purchase-add` takes optional `tax` and `tip`, and every purchase now prints `items`, `tax`, `tip` and `total`.
- **`charge-set`:** it changes either or both on a stored purchase. The old amounts are kept, because the project's records say nothing gets deleted.
- **`totals`:** tax and tip are each shared in proportion to item amounts, and the parts still add up to `total`. This follows later line assignments and splits.
- **Storage:** there is a new migration (`0009_tax_and_tip.sql`) and a new decision record (`docs/adr/0023`).

**Choices you might want to change** (all are in `QUESTIONS.md`):
- **Returns:** returning an item takes off only the item money. Its part of the tax and tip stays with whoever had it.
- **Setting shares by hand:** your product record says a person can set someone's share of tax or tip themselves. The ticket gives no command for that, so I didn't build it.
- **Other uses of `total`:** search limits, `purchase-count` and duplicate detection now include tax and tip. Gift totals don't.
- **Refusals:** `charge-set` answers `conflict` on an undone purchase, and `invalid_input` if you give neither amount.

**An existing conflict you should decide on:** your product record says a purchase removed as a duplicate can always be fetched by its id. ADR 0016 and the current code say the opposite, and `purchase-get` answers `not_found`. I left it unchanged because it's outside this ticket.