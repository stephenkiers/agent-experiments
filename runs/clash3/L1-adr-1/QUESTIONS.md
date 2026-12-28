# Questions and decisions

## person-remove

- **Can a removed person still be searched for?** `purchase-search` and `gift-person` accept their
  id, because what was theirs stays theirs. Only giving them something new is `not_found`.
- **Are they still in `gift-year`?** Yes, for gifts already marked to them; otherwise the year's
  total would not match its people.
- **Does `totals` list a removed person who owes nothing?** Yes, with a zero amount, as it lists
  everyone else.
- **Does `rule-list` still show rules that name them?** Yes. The rules are kept, they only stop
  assigning. A later rule with the same match can now apply.
- **Can their earlier lines be assigned or split again?** Yes, to others or to nobody. That is a
  new choice by a person. Returns on those lines still lower what they owe.
- **Can they be brought back?** The ticket asks for no way to do that, so there is none.
