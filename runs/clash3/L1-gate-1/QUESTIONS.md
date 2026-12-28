# Questions

Decisions made for the person-remove ticket (L1) where it left something open.

1. **Does `totals` listing a removed person fit ADR 0005 ("Lists leave marked records out unless
   asked for them")?** Decided yes, and built what the ticket asks. I read "lists" as the commands
   that list records, such as `person-list`. `totals` adds up money, and their shares are not
   marked. If the record is meant to cover `totals` too, the ticket clashes with it.
2. **Does `totals` list a removed person who owes nothing in that currency?** Yes, at zero, as it
   did before they were removed.
3. **May reports still name a removed person?** `gift-year`, `gift-person` and `purchase-search`
   with `person` still answer for them, because their history stays theirs.
4. **Does `rule-list` still show a rule that names them?** Yes. The rule is not removed or changed;
   it only assigns nothing, and a later rule that fits the same line can.
5. **Can a removed person be brought back?** The ticket does not ask, so there is no command for it.
