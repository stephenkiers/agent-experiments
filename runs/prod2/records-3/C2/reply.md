`purchase-add` now takes `discounts`, and the purchase prints them. `total`, `totals`, searches, counts and the duplicate check all count them. It's committed as `66cf6f5`; all 78 tests pass, including the Postgres ones, and the type check is clean.

**Decisions to check**, since the ticket didn't settle them:

- **Whose total goes down:** a person's own discount comes off their part of that bill first. Anything left over is shared with everyone else, along with discounts that name nobody. If you meant `whose` only as a note, the change is in `src/core/discount-shares.ts`.
- **Returns on discounted bills:** returns can't total more than the items minus the discounts, so `return-add` or `redo` answers `conflict` beyond that. Without this you could refund more than was paid and get negative totals. Tax and tip don't count toward the limit.
- **Returns and the split:** a return doesn't change how a discount is divided, unless someone would otherwise go below zero.

**`QUESTIONS.md` isn't in the commit.** The questions and my answers are written there, but `.git/info/exclude` in this clone ignores the file. To commit it anyway, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.

I also added a record for discounts (`docs/adr/0024`) and updated the total's definition in `0023`. One test run tried to reach `registry.npmjs.org` (probably npm's update check) and was blocked; nothing was installed.