Tax and tip are in and committed (`398afcc`). The type check passes and all 72 tests pass, including the ones that run against Postgres.

- **Adding and changing:** `purchase-add` takes optional `tax` and `tip`. The new `charge-set` command changes either or both on a stored purchase.
- **Output:** purchases now show `items`, `tax`, `tip` and `total`.
- **Totals:** each person and project gets a part of tax and tip in proportion to what they have of that purchase's lines. The figures still add up to `total`.
- **Storage:** a new migration adds a table for tax and tip. Replaced values are kept, because `docs/adr/` says nothing is deleted, and backup and restore include them. I added ADR 0023 and updated ADR 0020. Nothing in the ticket clashed with an existing record.

The ticket left some points open. These are the ones most worth checking, and all are in `QUESTIONS.md`:

- **Returns don't give back tax or tip.** Even after a full return, `totals` still counts them. If a refund included them, lower them with `charge-set`.
- **The new `total` is used everywhere.** Search limits, `purchase-count` and the duplicate check include tax and tip, so the same items with and without a tip are no longer flagged as duplicates.
- **Gift totals leave them out.** `gift-year` and `gift-person` still count line amounts only, since the ticket only mentions `totals`.
- **Edge cases:** `charge-set` on an undone purchase is a `conflict`, and with neither amount it is `invalid_input`. If every line is zero, tax and tip stay unassigned.

The sandbox also blocked a connection to `registry.npmjs.org` during the test runs, probably npm checking for updates. The tests didn't need it.