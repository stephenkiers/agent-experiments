# Open questions and what was decided

## person-remove

1. **Can the past of a removed person still be asked about?** `gift-person` and
   `purchase-search {"person": ...}` still answer for them, and `gift-year` still lists their
   gifts. The ticket refuses only new lines, assignments, splits, rules and gifts.
2. **Does `rule-list` still show their rules?** Yes. The ticket says they assign nothing, not that
   they are gone.
3. **Does `totals` list a removed person who owes nothing in that currency?** Yes, with a zero,
   as it does for everyone else.
4. **Do a removed person's past choices still count against a suggestion?** Yes. If lines of one
   description went partly to them and partly to someone else, there is still no agreement, so
   nothing is suggested.
5. **Can a removed person be brought back?** Not asked for, so there is no command for it. The
   mark is kept, so one can be added later.
