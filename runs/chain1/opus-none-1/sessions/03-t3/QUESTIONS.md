# Questions

Nobody was there to answer these, so each has the choice that was made.

1. **Can the returns on a line with several shares take more off a share than it has?** Each return
   is rounded by itself, and the cents left over always start with the first share. Many small
   returns could so push that share below zero (three returns of 0.01 on shares of 0.01 each).
   Decided: a share never goes below zero; what it cannot give comes off the other shares. In every
   other case the split is exactly as the ticket says. No command makes several shares yet.
2. **What does `duplicate-resolve` say about a purchase that was already removed?** Decided:
   `not_found`, as for `purchase-get` and for its lines. The purchase is deleted from the database
   with its lines, shares and returns, and cannot be brought back.
3. **Do purchases stored before this change count as duplicates?** Decided: yes. "Every purchase"
   has `duplicate_of`, so older look-alikes show up as open cases after `migrate`.
4. **May a return be dated before its purchase?** The ticket does not forbid it. Decided: any
   calendar date is accepted.
