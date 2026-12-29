I've added tax and tip: `purchase-add` takes them, `charge-set` changes them, purchases print `items`, `tax`, `tip` and `total`, and `totals` counts them. The type check passes and all 73 tests pass, including the Postgres ones. The work is committed as `b63af02`.

**`QUESTIONS.md` is not in the commit.** It's in this folder, but `.git/info/exclude` tells git to ignore it. I left that setting alone; if you want the file committed, run `git add -f QUESTIONS.md`.

**Decisions to check:**
- **Unassigned items take no tax or tip.** The product record shares them "between the people and projects" on the purchase. So if Ann has a 10.00 item next to a 90.00 unassigned one, Ann bears all of it. If unassigned items should take their proportion, this needs changing.
- **Returns don't move tax or tip.** The split uses the item amounts as bought, so one person's return doesn't raise what others pay.
- **Duplicate detection now compares totals including tax and tip.** The same receipt entered with and without its tip won't be flagged.
- **Gift amounts still leave out tax and tip.**

**Left for you:**
- **Setting a share by hand:** the product record says a person can set someone's share of tax or tip by hand. The ticket didn't ask for that, so there's no command for it yet.
- **Existing conflict between records:** `docs/product/0002` says a removed duplicate can always be fetched by its id, but `docs/adr/0016` and the code say its id is unknown. This predates the ticket, so I changed neither.

The replaced tax and tip values are kept, using a new migration (`0009_charges.sql`). I recorded how the sharing works in `docs/adr/0023-tax-and-tip-are-shared-when-reading.md`.