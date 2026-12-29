# Questions, and what was decided

Nothing in the tax and tip ticket (S1) clashes with a record in docs/adr/. These were left open.
The rules chosen are recorded in docs/adr/0023.

1. **How are tax and tip divided between people and projects?** In proportion to what each has of
   the line amounts, with unassigned items taking their part. Tax and tip are divided together, once
   per purchase. Real tax may fall on some items only (food is often exempt), which is not modelled.
2. **Does a return take tax or tip back with it?** No. The return counts for exactly the amount
   entered, and each person keeps their part of tax and tip, even if they returned everything. If
   the shop gave tax back, lower it with `charge-set`.
3. **Tax or tip on a purchase whose items come to zero?** It is unassigned.
4. **`charge-set` on an undone purchase?** `conflict`, as for other changes to an undone purchase.
5. **`charge-set` with neither `tax` nor `tip`?** `invalid_input`.
6. **Do search (`min_total`, `max_total`), `purchase-count` and the duplicate check use the new
   total?** Yes. One result: the same bill entered once with its tip and once without is not flagged
   as a duplicate, and `charge-set` does not check again. Should duplicates compare items instead?
7. **Do gift amounts include a part of tax and tip?** No. A gift's amount is still the line less its
   returns. For what a child's presents really cost, you may want it included.
8. **Receipt readers.** Neither layout has a place for tax or tip, and `columns` requires `TOTAL` to
   be the sum of the items. So a receipt that shows tax cannot be read as it stands; add the tax
   afterwards with `charge-set`, leaving `TOTAL` as the items. Should the layouts learn these lines?
