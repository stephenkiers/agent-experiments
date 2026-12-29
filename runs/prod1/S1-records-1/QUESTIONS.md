# Questions from S1: tax and tip

Each has the decision that was taken.

1. **How is tax and tip divided between people and projects?** In proportion to what each share was
   bought for, both added together. The part belonging to lines for nobody is unassigned (ADR 0023).
2. **Does returning a line take off some tax or tip?** No. A return records money given back on the
   line only, and the ticket counts every purchase's tax and tip in full. A person whose line was
   returned therefore still has their part. If the shop refunded tax, `charge-set` can lower it.
3. **What if every line is 0.00 but there is tax or tip?** It is all unassigned.
4. **Which total do `min_total`, `max_total`, `purchase-count` and the duplicate check use?** The new
   one, with tax and tip. So the same bill typed once with its tip and once without is not flagged.
   `charge-set` does not check for duplicates again or change an existing flag.
5. **Do gift amounts include tax and tip?** No. The ticket names `totals` only; a gift is still the
   line amount less returns.
6. **Should receipt readers read tax and tip?** Not asked. A purchase from a receipt has neither until
   `charge-set`. The `columns` layout's `TOTAL` is still the sum of the items.
7. **What does `charge-set` do with neither amount, or on an undone purchase?** Neither is
   `invalid_input`; an undone purchase is `conflict`.
