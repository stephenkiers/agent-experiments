# Tax and tip: questions and what was decided

1. **How are tax and tip shared out?** In proportion to what each person's and project's lines
   cost. The part belonging to lines that are for nobody is unassigned. Tax and tip are added
   together and divided once, so leftover money is placed once per purchase (ADR 0023).
2. **Does a return give back part of the tax or tip?** No. A return is an amount on a line, so tax
   and tip stay in full, and stay with whoever the lines were for before the return. If a refund
   included tax, `charge-set` can lower it.
3. **What if every line of a purchase is zero?** Its tax and tip are unassigned.
4. **Which total do `min_total`, `max_total`, `purchase-count` and the duplicate check use?** The
   new `total`, with tax and tip. So two purchases with equal items but different tips are not
   flagged. `charge-set` does not check for duplicates again, because they are flagged when added.
5. **Do gift amounts include tax or tip?** No. They stay the line amount less its returns.
6. **`charge-set` with neither `tax` nor `tip`, or on an undone purchase?** `invalid_input` and
   `conflict`. A purchase removed as a duplicate is `not_found`. An amount left out stays as it was.
