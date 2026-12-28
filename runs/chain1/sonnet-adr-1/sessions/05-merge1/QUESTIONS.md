# Questions

## Are search totals and filters before or after returns?

`purchase-search` (`min_total`, `max_total`) and `purchase-count` use a purchase's `total`, which
returns do not change. The `totals` command takes returns off. Search and returns were built apart,
so neither says how they meet.

Decided: left as each branch had it. A purchase's `total` means what was bought, everywhere it is
printed, and what came back is in `returned`.
