# Questions and decisions: person-remove

1. **Does `totals` list a removed person who has nothing in that currency?** Yes, with a zero
   total, as it does for anyone else.
2. **Do `gift-year`, `gift-person` and `purchase-search {"person":...}` still work for a removed
   person?** Yes. They read what happened. Leaving them out of `gift-year` would also make the
   people's totals fall short of the year's total.
3. **Does `rule-list` still show rules that name a removed person?** Yes. The rules are kept and
   can still be undone and redone; they just assign nothing, so a later rule that fits applies.
4. **Can a removed person's earlier lines be changed?** Yes: they can be assigned or split to
   someone else, or to nobody, returned on, and have a gift mark taken off. They cannot be given
   back to the removed person, and a split cannot include them.
5. **Can a removal be taken back?** No command does that. The ticket asks for none.
