# Open questions, and what was decided

1. **Record 0005 said no command removes a row for good; the ticket asks for that.** The ticket wins,
   for closing a year only. The record is rewritten. A backup made before closing still holds what was
   cleared.
2. **What belongs to a cleared purchase?** Also its replaced shares and gift marks, its returns, the
   duplicate cases that name it on either side, and the settled receipt it came from, with its text.
3. **Is a year closed in one currency or in all?** In all: it is the year that is put away. `currency`
   only chooses what the summary shows.
4. **Do returns, gift marks, `duplicate-resolve`, undo and redo still work in a closed year?** Yes. The
   ticket forbids only adding, assigning and splitting. So a closed year's figures can still change, and
   a purchase undone after closing stays (closing again changes nothing).
5. **What does `rule-apply` do with lines of a closed year?** It passes them by, and does not fail.
6. **A waiting receipt turns out to be dated in a closed year.** `receipt-retry` settles it as failed.
   Failing the whole retry would block every other receipt for good.
7. **Which years are accepted?** Any whole number that JSON can hold exactly, also one without purchases.
