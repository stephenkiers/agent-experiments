# Questions from S1: tax and tip

Each has the choice made, so the work could go on.

1. **How are tax and tip shared out?** In proportion to what each person or project has on the
   purchase, with lines for nobody taking their part as unassigned (ADR 0023). Tax is not the same
   on every item in real shops, and a tip may be shared evenly between diners; neither is modelled.
2. **Does a return give back tax or tip?** No. `return-add` takes off the line amount only, and
   `totals` keeps the whole tax and tip with the same shares, even for a line returned in full. A
   shop would usually refund the tax: it can be lowered by hand with `charge-set`.
3. **Which "total" do `purchase-count`, `min_total`, `max_total` and duplicate detection mean?**
   The new one, with tax and tip. So a purchase entered with its tax is not flagged as a copy of
   the same one entered without it. `charge-set` does not check for duplicates again (ADR 0016:
   they are flagged when added), and leaves an existing flag as it is.
4. **Do gifts count tax and tip?** No. `gift-year` and `gift-person` still give line amounts.
5. **Can tax and tip be set on an undone purchase?** No, `conflict`, as for its lines (ADR 0020).
6. **`charge-set` with neither `tax` nor `tip`?** `invalid_input`.
7. **ADR 0015 says a purchase's total is never rewritten. Does that rule out `charge-set`?** Read
   as being about returns, so no. No total is stored, and the replaced tax and tip are kept. Please
   say if the record was meant to forbid any change to a total.
8. **Receipts.** The `plain` and `columns` layouts have no tax or tip rows, so a receipt read
   through them has neither; `charge-set` adds them afterwards. New layout rows were not asked for.
