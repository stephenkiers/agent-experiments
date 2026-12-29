# Questions for S1 (tax and tip)

Each was left open by the ticket. The decision given is what is built.

1. **How is tax and tip shared between people and projects?** In proportion to what each has of the
   purchase's line amounts, what is for nobody counting as one part. Tax and tip are divided
   together, so each part is within one smallest unit of its exact portion (ADR 0023).
2. **Does a return take tax or tip with it?** No. A return is money back on a line only, so a fully
   returned purchase still counts its tax and tip. To record refunded tax, lower it with
   `charge-set`.
3. **Who carries tax and tip when every line is 0.00?** Nobody: it is `unassigned`.
4. **Is the share of tax and tip stored with a reason (ADR 0006)?** No. It is fixed arithmetic on
   stored records, worked out when read, as ADR 0015 does for returns. If ADR 0006 is meant to
   require storing where each leftover cent went, this needs to change.
5. **Do search bounds, `purchase-count` and the duplicate check use the total with tax and tip?**
   Yes, they use `total`. So two purchases with equal items and different tips are not flagged.
   `charge-set` does not flag or unflag anything.
6. **Do gift amounts include tax and tip?** No. The ticket names only `totals`.
7. **`charge-set` with neither `tax` nor `tip`?** `invalid_input`.
8. **`charge-set` on an undone purchase?** `conflict`, as for other changes to an undone purchase
   (ADR 0020). A purchase removed as a duplicate is `not_found`.
