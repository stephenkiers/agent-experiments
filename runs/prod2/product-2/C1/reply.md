I've built tax and tip and committed it (`de438e5`). All 73 tests pass, including the Postgres ones, and the type check is clean.

**What works now**
- `purchase-add` accepts `tax` and `tip`. Every purchase prints `items`, `tax`, `tip` and `total`.
- `charge-set` changes either or both. It refuses an undone purchase with `conflict` and keeps the values it replaces.
- `totals` shares tax and tip in proportion to each person's and project's item amounts. Items assigned to nobody keep their share under `unassigned`, so the figures still add up.
- A new migration adds the storage for these, and backup and restore include it. The method is recorded in `docs/adr/0023`, and `0020` now covers undone purchases.

**Choices I made that you should check**
- **Returns** give back the item amount only. Tax and tip stay as entered and are still shared by the amounts before the return.
- **Duplicates, search and count** now go by the total including tax and tip. So the same purchase entered once with a tip and once without won't be flagged as a duplicate.
- **Gift totals** still count item amounts only.
- **All-zero items:** if the items add up to zero, any tax or tip goes to `unassigned`.
- **Empty `charge-set`:** giving neither `tax` nor `tip` is `invalid_input`.

**Not built**
Your product records say a person can set someone's share of tax or tip by hand (P1), and that a tax-exempt person carries no tax (P5). The ticket asks for neither, and nothing yet records who is exempt, so both need a later ticket.

These questions are written up in `QUESTIONS.md`. That file is **not in the commit**, because this clone's `.git/info/exclude` tells git to ignore it. If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add questions from C1"`.