Tax and tip now work as the ticket describes, and the change is committed. The type check passes, and all 72 tests pass, including the Postgres ones.

- **Commands:** `purchase-add` takes `tax` and `tip`, the new `charge-set` changes them, and purchases print `items`, `tax`, `tip` and `total`.
- **Totals:** tax and tip are shared in proportion to each person's or project's item amounts. Items assigned to nobody keep their part in `unassigned`.
- **Storage:** a new migration adds a `charges` table. Replaced values are kept rather than overwritten, and they survive backup and restore.
- **Records:** I added ADR 0023. I also updated ADR 0020 so that `charge-set` on an undone purchase returns `conflict`.

Two things need your attention (both are in `QUESTIONS.md`):

1. **Setting shares by hand isn't built.** Your product record P1 says a person can set any tax or tip share by hand. The ticket only asks for the amounts and names no command for shares, so I didn't invent one. You'll probably want a follow-up ticket.
2. **Existing mismatch, not changed:** P2 says a purchase removed as a duplicate can always be fetched by its id. ADR 0016 and the current code return `not_found`.

These are the main choices I made where the ticket was silent, so change any you'd have decided differently:
- **Returns:** returning an item doesn't move or reduce any tax or tip.
- **Duplicates:** they're now compared on the total including tax and tip. The same bill entered with and without the tip won't be flagged.
- **Receipts:** the receipt readers don't pick up tax or tip, so add them afterwards with `charge-set`.