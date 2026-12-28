# Questions raised while merging t2, t3 and t4

Returns (t3) and search and count (t4) were written apart, so neither says how they meet.
In each case the merged code does what the branches already did.

1. **Should `purchase-count` and `min_total` / `max_total` take returns off?**
   Decided: no. They use the purchase's `total`, which is what was bought; `returned` is shown
   beside it. So for a currency with returns, the sum from `purchase-count` is higher than the
   `total` from `totals`, which does take them off.

2. **Is a line that was returned in full, and is for nobody, still `unassigned`?**
   Decided: yes. `unassigned` in search and count means a line with no share, whatever its amount.

3. **Does the `person` / `project` filter find a share of nothing** (a split can give `"0.00"`),
   **or one whose amount was all returned?**
   Decided: yes. The line still names them.

4. **Are open duplicate cases found and counted?**
   Decided: yes, as `purchase-list` and `totals` include them until they are removed.
