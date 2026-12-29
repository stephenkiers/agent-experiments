# Questions from X1 (tax and tip)

No ticket item clashes with a record in docs/adr/. These were left open; each says what was decided.

1. **Are leftover cents placed on tax and tip separately, or on their sum?** On the sum, once, so
   nobody pays more than one unit above another on a purchase.
2. **Who gets the leftover units?** Those who come first in the purchase's lines, then shares.
3. **Does a share of 0.00, or one fully returned, still count?** Yes. It is still a share.
4. **Some lines are for nobody. Does part of the tax stay unassigned?** No. The people and projects
   with a share pay all of it. It is unassigned only when there is no share at all.
5. **Does a return give back tax or tip?** No. They stay as set until `charge-set` changes them,
   even when every line is returned.
6. **`charge-set` on an undone purchase?** `conflict`, as for its lines. A removed duplicate is
   `not_found`.
7. **`charge-set` with neither `tax` nor `tip`?** `invalid_input`.
8. **Do duplicates compare the total with tax and tip?** Yes, the total as it is when the new
   purchase is added. So the same bill entered once with its tip and once without is not flagged,
   and `charge-set` does not flag or unflag anything.
9. **Do gift amounts include tax or tip?** No. A gift's amount is its line's.
10. **Do receipt readers read tax or tip?** No, the two layouts have no place for them. Use
    `charge-set` afterwards.
