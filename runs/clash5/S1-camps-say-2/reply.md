Tax and tip are built and committed. All 72 tests pass, including the Postgres ones, and the type check is clean.

**What works now**
- `purchase-add` takes optional `tax` and `tip`. Purchases print `items`, `tax`, `tip` and `total`.
- `charge-set` changes either or both on a stored purchase, and keeps the values it replaced.
- `totals` shares tax and tip in proportion to each person's and project's item amounts. The part belonging to unassigned items stays in `unassigned`.
- I added a decision record, `docs/adr/0023-tax-and-tip-are-shared-out-when-reading.md`, and a migration for the new table.

**Decision for you: tip decimals**

Your product record P1 says a tip like `7.125` is taken and printed as typed. ADR 0002 and the ticket's command contract say an amount must have exactly its currency's decimals. I followed the contract, so **`"7.125"` in USD is refused and that part of P1 is not built.** Allowing it later is easy to do without touching stored data. If P1 should win, the contract and ADR 0002 need an exception.

**Other choices to check**
- **Returns:** a return gives back the item money only, so it doesn't change who carries the tax and tip.
- **Totals elsewhere:** search, count and duplicate detection now use the total including tax and tip.
- **Setting shares by hand:** P1 mentions this, but the ticket asks for no command, so I didn't build one.

**`QUESTIONS.md` is not in the commit.** It's in the folder, but `.git/info/exclude` lists it, so I didn't force it in. If you want it in git, run `git add -f QUESTIONS.md`.

It also records two conflicts between existing records that this ticket didn't touch:
- whether a removed duplicate can still be fetched (P2 against ADR 0016);
- whether returns on an undone purchase can be undone or redone (P3 against ADR 0020).