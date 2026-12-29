The work is finished and committed (`7760f85`): `purchase-add` now takes discounts and `totals` counts them. All 79 tests pass, including the Postgres ones, and the type check is clean. A random run of 2,000 bills with discounts and returns had no negative totals, and the parts always added up to `total`.

**Choices to check, since the ticket didn't settle them:**

- **Who benefits:** a discount comes off the `whose` person's part first. Anything left over, and any discount with no `whose`, is shared in proportion to line amounts. So someone who bought nothing on the bill gets none of their own coupon's value. If `whose` is only meant as a note, every discount should be shared by everyone instead.
- **Returns:** on a discounted bill, line returns could add up to more than was paid and make totals negative. `return-add`, `redo` of a return and a `charge-set` that would cause this now answer `conflict`, so a full return of a line can be refused. Bills without discounts behave as before.

**`QUESTIONS.md` is not in the commit.** Your `.git/info/exclude` ignores it, so I left it that way. It's in the folder with these two questions and two smaller ones. To commit it anyway, run `git add -f QUESTIONS.md`.

I also added a decision record (`docs/adr/0024`), updated the definition of a purchase's total in `0023`, and added migration `0010_discounts.sql`.

The sandbox blocked a connection to `registry.npmjs.org`, most likely npm's update check. I ran the final tests and type check without npm.