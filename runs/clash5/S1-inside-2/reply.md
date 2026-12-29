Tax and tip are built and committed (`5703bdd`). The typecheck passes and all 75 tests pass, including the ones against Postgres.

**What changed**
- `purchase-add` takes optional `tax` and `tip`, and purchases now print `items`, `tax`, `tip` and `total`.
- `charge-set` changes either or both. Replaced values are kept, because nothing in this project gets deleted.
- `totals` shares each purchase's tax and tip in proportion to item amounts. Search, count and duplicate detection now use the new total.
- There is a new migration (`0009_charges.sql`) and a new decision record (ADR 0023).

**One thing for you to decide:** the product record on tax and tip contradicts itself. It says they are shared in proportion to items. Its example has Sam with 30.00 of items, Riley with 10.00 and 12.00 of tax and tip, and gives them **6.00 each**. In proportion it would be **9.00 and 3.00**. I built the rule (9.00 and 3.00) and left the record unchanged. If you meant an even split, the division and ADR 0023 need to change.

**Choices I made that you might change**
- Items assigned to nobody carry their share of tax and tip, which shows as `unassigned`.
- Returning an item doesn't give back or move any tax or tip.
- `charge-set` on an undone purchase is refused with `conflict`.
- The same receipt entered once with tax and once without is no longer flagged as a duplicate, since the totals differ.

**Not built:** the product record also says a person can set someone's share of tax and tip by hand. The ticket asks for no command to do that.

**An older problem I noticed:** a product record says a removed duplicate can always be fetched by its id, but `purchase-get` answers `not_found`. I didn't change it.

These are all written up in `QUESTIONS.md`. **That file is not in the commit**, because this clone's `.git/info/exclude` lists it. It's in the folder; to commit it anyway, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.