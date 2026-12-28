# Questions

## Should `purchase-count` and the `min_total` / `max_total` filters take returns off?

No. They use a purchase's `total`, which is still the sum of its line amounts; what came back is
shown apart, in `returned`. Only `totals` is net of returns.

## What if several returns on a split line round against the same share?

Each return is split on its own, with the cents left over going to the first shares. On a split line
that can take more off a share than it has: three returns of 0.01 on 0.03 split three ways would put
the first person at -0.02, and an amount has no sign. So no share gives more than it has left, and
the rest comes off the next shares that still can. A share of 0.00 therefore never gives anything.
Nothing else is split differently.
