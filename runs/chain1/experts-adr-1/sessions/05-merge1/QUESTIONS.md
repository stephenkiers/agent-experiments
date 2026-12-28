# Questions met while merging t2, t3 and t4, and what was decided

**Two branches each added migration 002.** Migrations are recorded by file name, so t3's was renamed
to `003_returns_duplicates.sql`. This assumes no database that matters was migrated from the t3
branch alone. One that was would fail on `migrate`, because the renamed file would be run again.

**The same for decision record 0013.** The record about search is now 0015.

**What happens to returns when a line is split?** They are placed again on the new shares, as t3
already did for a reassignment.

**Are search and count before or after returns?** Before. `min_total`, `max_total` and the sums of
`purchase-count` use `total`, which stays gross. `totals` is the command that takes returns off.

**Is a line with no share "unassigned" when all of it was returned?** Yes, `unassigned` in search
goes by shares only, although `totals` then counts no unassigned money for it.
