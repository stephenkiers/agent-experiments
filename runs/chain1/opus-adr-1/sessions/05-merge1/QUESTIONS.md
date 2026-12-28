# Questions

**Two branches had a migration 0002. Which one is renumbered?**
The split keeps `0002-split-lines.sql`; returns and duplicates became `0003-returns-and-duplicates.sql`.
Neither had been merged, so record 0004 allows it. A database migrated from `main` or `t2` goes on
without trouble. A database that was migrated from the branch `t3` itself does not: `migrate` fails
there and changes nothing. I took it that no such database has to be kept.

**Three branches had a decision record 0013. Which numbers do they get?**
In the order of the branches: 0013 split, 0014 returns, 0015 duplicates, 0016 search.

**Do `min_total`, `max_total` and the totals of `purchase-count` go by what was paid, or by what is
left after returns?**
By what was paid. That is the `total` a purchase prints, and returns leave it as it was; `totals` is
the command that takes returns off.

**Do searches and counts include purchases that look like a duplicate, or were removed as one?**
An open case is included, as in `purchase-list` and `totals`. A removed purchase is not.

**The split and the returns each had their own code for leftover cents. Is that wanted?**
Record 0002 wants the rule in one place, so both now use `src/core/divide.ts`. The results are the
same as before.
