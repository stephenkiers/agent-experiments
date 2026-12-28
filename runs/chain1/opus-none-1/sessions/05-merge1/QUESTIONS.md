# Questions

Left open by merging t2 (splits), t3 (returns, duplicates) and t4 (search).

1. **Do returns change what `purchase-search` and `purchase-count` add up?** Decided: no.
   `min_total`, `max_total` and the totals of `purchase-count` go by the `total` of a purchase as it
   is printed, and a return leaves that as it was (it shows in `returned`). Only the `totals`
   command counts what is left after returns.
2. **Are open duplicates found and counted by the search?** Decided: yes. They are purchases like any
   other until `duplicate-resolve` removes them, as in `purchase-list` and `totals`.
3. **Which split do returns follow when a line is split after a return?** Decided: the one the line has
   now, as with `line-assign`. `totals` divides the returns over the shares as they stand.
