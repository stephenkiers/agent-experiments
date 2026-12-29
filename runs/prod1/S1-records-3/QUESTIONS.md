# Questions, and what was decided

## Tax and tip (S1)

1. **How are tax and tip divided between people and projects?** In proportion to the line amounts
   each share holds; the part on lines for nobody is unassigned. Tax and tip are added together and
   divided once per purchase, with leftover units going to the earliest parts (ADR 0002).
2. **Does a return change who carries tax and tip?** No. They are divided by the amounts as bought,
   and a return takes off only its amount. So a purchase that is returned in full still counts its
   tax and tip in `totals`. If a shop refunds tax, lower it with `charge-set`.
3. **What if every line is 0.00 and there is a tax or tip?** All of it is unassigned.
4. **Does the duplicate check compare the total with tax and tip?** Yes, it compares `total`. So
   does `purchase-search` (`min_total`, `max_total`) and `purchase-count`. `charge-set` does not
   check for duplicates again, as they are flagged only when a purchase is added (ADR 0016). A
   receipt carries no tax or tip, so one read for a purchase typed with them is flagged only if its
   items add up to that total.
5. **Do gift amounts include tax and tip?** No. A gift's amount is still the line less its returns.
6. **`charge-set` with neither `tax` nor `tip`?** `invalid_input`.
7. **`charge-set` on an undone purchase?** `conflict`, as for its lines (ADR 0020). On a purchase
   removed as a duplicate, `not_found`.
