# Questions and decisions (T2: line-split)

The ticket left these open. Nobody was available to answer, so this is what was decided.

1. **Same person or project named twice in `parts`.** The ticket says "nobody is named twice" but
   not which error. Decided: `invalid_input`, and the line stays as it was.

2. **Which error when the line does not exist.** Decided: the input is checked first (so a bad
   `by` or `parts` is `invalid_input` even for a missing line), then the line is looked up
   (`not_found`), then the values are checked against the line's amount and quantity
   (`invalid_input`), then the people and projects are looked up (`not_found`).

3. **A part with a zero value or a zero amount.** The ticket does not forbid it. Decided: allowed,
   such a part gets `"0.00"`. (For `share`, `percent` and `quantity` a value of 0 is refused, as
   the ticket says values are 1 or more, or 1 to 100.)

4. **A part that names both a person and a project, or neither.** Decided: `invalid_input`.

5. **Where the shares are kept.** Decided: a new table `purchase_line_shares` (one row per part,
   in order). A split line has no `person_id` or `project_id` of its own. `line-assign` deletes
   the shares, so it takes the place of the split. Existing databases get the new table from
   `migrate` (`CREATE TABLE IF NOT EXISTS`); no existing data changes.

6. **`line-split` on a line that is already split.** Decided: the new split replaces the old one.

7. **Rounding of `percent`, `share` and `quantity` with a value that is not a whole number**
   (for example `1.5`). Decided: `invalid_input`.
