Tax and tip are built as the ticket describes and committed. The type check is clean and all 72 tests pass, including those against Postgres.

- **Adding and changing:** `purchase-add` takes `tax` and `tip`, and the new `charge-set` command changes either or both.
- **Output:** purchases now print `items`, `tax`, `tip` and `total`.
- **Totals:** `totals` includes tax and tip, and people, projects and unassigned still add up to `total`.
- **Storage:** a new migration adds a table for tax and tip. Replaced values are kept, because `docs/adr/` says nothing is deleted, and backups include them.

The ticket didn't say how to divide tax and tip, so I chose these rules (recorded in `docs/adr/0023`):

- **Who pays what:** each person, project and the unassigned items take a share in proportion to their item amounts.
- **Returns:** they don't reduce anyone's tax or tip, even if a person returns everything. If the shop refunded tax, lower it with `charge-set`.
- **Undone purchases:** `charge-set` on one returns `conflict`.

Three things you might want to change, all in `QUESTIONS.md` with the other decisions:

- **Duplicates can slip through:** they are compared on the new total, so the same bill entered once with the tip and once without isn't flagged.
- **Gifts:** gift amounts still leave out tax and tip.
- **Receipts:** neither receipt layout can read a tax or tip line. Add them afterwards with `charge-set`.

Nothing in the ticket clashed with an existing decision record. I did reword `0015` and `0020` slightly to cover the new behaviour.