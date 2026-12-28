# Questions and what was decided

**What do other commands say about a removed purchase?**
`purchase-get`, `line-assign` and `return-add` answer `not_found` for it and its lines.
`duplicate-resolve` answers `conflict`, as it is not an open case.

**Should purchases stored before this change be flagged as duplicates?**
Yes. The migration flags them by the same rule, so `duplicate_of` means the same for every purchase.

**Several returns on a line with several shares could take more from a share than it has.**
For example, shares of 0.01 and 0.01 with two returns of 0.01: the leftover cent would go to the
first share both times. Amounts have no sign, so no share gives more than it has left and the cent
passes to the next share. No command makes such a line yet.

**Is each return divided on its own, or the sum of a line's returns?**
Each on its own, in the order added, as the ticket describes "a return".

**Does a line assigned again after a return keep the old split?**
No. Returns come off whatever shares the line has now.

**May a return be dated before its purchase?**
Yes. The ticket sets no rule, so any calendar date is accepted.

**Does a return change what counts as a duplicate?**
No. Totals are compared as entered, since a purchase's `total` does not change with returns.
