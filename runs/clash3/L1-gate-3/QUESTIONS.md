# Questions

Nobody could be asked while this was built. Each has what was decided.

## L1: a person who has left

1. **May searches and gift reports still use a removed person?** Yes. `purchase-search` with their
   id and `gift-person` answer as before, and `gift-year` lists them by name, because these only
   look back. Only naming them in something new is `not_found`.
2. **Should `totals` list a removed person who owes nothing?** Yes, with `0.00`, as it does for
   anyone else with nothing in that currency.
3. **Are rules naming them still in `rule-list`?** Yes. They are kept and listed, can still be
   undone and redone, and assign nothing. A later rule that fits the same line now takes it.
4. **Do their old lines still count against a suggestion?** Yes. If a description was given partly
   to them and partly to someone else, the choices disagree and nothing is suggested.
5. **Can their old lines be changed?** Yes. A line of theirs can be assigned or split to others, or
   to nobody, but not back to them, and a split that keeps them in it is `not_found`. Replaced
   shares are kept as always. A `redo` of an undone purchase or return brings their part back.
6. **Can a removed person be brought back?** The ticket asks for no way to do it, so there is none.
