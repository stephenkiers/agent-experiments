# Questions, and what was decided

## Tax and tip (X1)

1. **When a line is returned, does some tax come back?** No. A return comes off its line only. Tax
   and tip stay, even if every line is returned, and the same people still share them. To record
   refunded tax, lower it with `charge-set`.
2. **Are tax and tip divided together or one at a time?** Together, so two sharers never differ by
   more than one smallest unit.
3. **Who gets the leftover cent?** Sharers in the order they first appear on the purchase's lines.
4. **Does a share of 0.00, or one wholly returned, count as "a share in the purchase"?** Yes.
5. **Do `purchase-search` (`min_total`, `max_total`), `purchase-count` and duplicate detection use
   the new `total`?** Yes. So two otherwise equal purchases with different tips are not flagged.
   `charge-set` does not raise or clear a duplicate flag: purchases are compared only when added.
6. **Do gifts include tax and tip?** No. A gift's amount is still its line less returns.
7. **`charge-set` with neither `tax` nor `tip`?** `invalid_input`.
8. **`charge-set` on an undone purchase?** `conflict`, as for changes to its lines.
9. **Should the receipt readers read tax and tip?** Not asked, so they do not. Use `charge-set`
   after `receipt-read`.
10. **ADR 0015 says a purchase's total is never rewritten.** Read as being about returns, which
    that record covers, so `charge-set` changing the total is not a clash. No total is stored.
