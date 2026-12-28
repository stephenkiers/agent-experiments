# Questions and decisions

## T2: line-split

- **Where the shares are stored.** A split is kept in a new table, `line_shares`, one row per part
  in the order given. A split line has `person_id` and `project_id` NULL on its purchase line.
  Decided this way so a line still holds one owner at most, and `line-assign` simply clears the
  shares. `migrate` creates the table on existing databases too (`CREATE TABLE IF NOT EXISTS`).
- **Order of checks.** The input is checked first (`by`, the parts, duplicates, value ranges), then
  the line is looked up (`not_found`), then the sums are checked against the line's amount or
  quantity (`invalid_input`), then the parts' persons and projects are looked up (`not_found`).
  Any failure leaves the line as it was.
- **Duplicates.** "Nobody is named twice" is checked on the person or project id only. A person
  and a project are never the same id, so they cannot clash.
- **Rounding.** Each part is rounded down to a cent; the leftover cents go one each, from the first
  part. For `amount` the values are the shares as given.
- **A split with one part** is allowed, since the ticket says "at least one part".
