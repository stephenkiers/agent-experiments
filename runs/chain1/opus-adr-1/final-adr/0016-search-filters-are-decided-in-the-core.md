# 0016 Search filters are decided in the core

Whether a purchase passes a filter is decided in one place in the core, `purchase-filter.ts`, and
every command that filters purchases uses it. Storage hands over the purchases in list order, leaves
out those that were removed or are undone, and narrows them by currency only (and, for finding
duplicates, by an exact date). So the rules, such as which letters count as the same (`fold-case.ts`), do not depend on
the locale of the database, and are the same with the in-memory storage. The price is that a search
reads every purchase in the currency; should that become too slow, storage may narrow further, but
the core still decides.

The total that is filtered on and counted is what was paid, before returns: the `total` the purchase
prints. `min_total` and `max_total` belong to no currency: they and the total are compared as plain
numbers, in thousandths.
