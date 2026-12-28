# Questions

## T3: returns and duplicates

1. **What do commands say about a purchase that was removed as a duplicate?** The ticket only says it
   leaves the lists and totals. Decided: `purchase-get`, and `line-assign` and `return-add` on its
   lines, give `not_found`. Resolving it a second time gives `conflict`, since its id was known once
   but it is not an open case.
2. **Are purchases that were stored before this change compared too?** The ticket says every purchase
   has `duplicate_of`. Decided: yes, the migration compares them once, so existing data may show open
   cases after `migrate`. Nothing is removed by it.
3. **What if rounding asks more of a share than it has left?** Two shares of 0.01 with two returns of
   0.01 would take both cents from the first share and leave it at -0.01, which an amount cannot be.
   Decided: a share stops at zero and the next share in order gives the cent. No command can make a
   line with several shares yet, so this cannot happen today.
4. **May a return be dated before its purchase?** The ticket does not forbid it. Decided: accepted.
5. **Is the split of a return done per return, or on the sum of the returns of a line?** Read from "a
   return comes off those shares": decided per return, so the leftover cents of each start with the
   first share.
