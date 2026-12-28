# 0019 A gift is a mark on a line, apart from its owner

A line can be a gift to one person, and it is still for whoever it is for (a scarf for the
project "Birthdays" can be a gift to Ana). So the gift is its own mark on the line, not an owner.

- A line has at most one active gift mark: `{to, occasion}`. Marking a line again replaces it, and
  the old mark is kept with when it was replaced (ADR 0005). Unmarking marks the active one
  replaced and writes no new row.
- `occasion` is optional free text; `null` when none was given.
- `gift-year` and `gift-person` count a gift's amount as its line amount less the returns on that
  line (ADR 0016). A gift whose line was fully returned still counts as a gift, at `0.00`.
- Lines of a purchase removed as a duplicate are not counted, because removed purchases are not
  listed by the store at all.
- A duplicate case that is still open is counted; it has not been removed.
