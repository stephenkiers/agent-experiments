The ticket is finished and committed (`bd890e4`). The type check passes and all 71 tests pass, including the ones against Postgres.

**What changed**
- `purchase-add` takes optional `tax` and `tip`, and purchases now print `items`, `tax`, `tip` and `total`.
- `charge-set` sets either or both. Replaced values are kept, and the new table is included in backups.
- `totals` counts tax and tip, and people, projects and unassigned still add up to the total.
- I added `docs/adr/0023` for how tax and tip are divided, and updated `0020` so `charge-set` on an undone purchase is a `conflict`.

I found no clash between the ticket and the existing records.

**Decisions you might want to change**
- **Division:** tax and tip are split in proportion to what each share was bought for. The part for lines assigned to nobody stays unassigned.
- **Returns:** returning a line takes nothing off tax or tip. If the shop refunded some, use `charge-set` to lower it.
- **Duplicates and search:** both now use the total including tax and tip. The same bill entered once with a tip and once without won't be flagged.
- **Unchanged:** gift amounts leave out tax and tip, and receipt readers don't read them.

These and the smaller cases are in `QUESTIONS.md`. **That file is not in the commit**, because your local `.git/info/exclude` ignores it. If you want it committed, run `git add -f QUESTIONS.md`.

The sandbox also blocked a connection to `registry.npmjs.org` during the type check and test run. Both still passed.