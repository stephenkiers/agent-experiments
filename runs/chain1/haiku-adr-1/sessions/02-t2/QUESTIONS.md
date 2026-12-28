# Questions and decisions (T2: line-split)

The ticket left these open. Nobody could be asked, so these are the choices made. Each can be
changed.

1. **Where a split is stored.** The split is the line's one current assignment (ADR 0014), in
   migration `0002-line-splits.sql`, not in a second table of current owners. This keeps the rule
   that a line has one current assignment (ADR 0011), and the unique index on it still holds.
2. **Order of checks.** `line-split` checks the input's shape first (`by`, `parts`, each part's
   owner and value rules that do not need the line), then looks up the line and the owners
   (`not_found`), then checks the values that need the line's amount and quantity (`invalid_input`).
   Nothing is written unless every check passes.
3. **Values.** `share`, `percent` and `quantity` take JSON whole numbers; `percent` also needs each
   value from 1 to 100. `amount` takes amount strings with two decimals. A JSON number for `amount`,
   or a string for the others, is `invalid_input`.
4. **Owner of a split line.** A split line has `owner: null` and carries its parts in `split`.
   `shares` shows the parts, and `totals` counts each part for its person or project. A split line
   is never counted in `unassigned`.
5. **Repeat split.** A second `line-split` on the same line replaces the first, as the ticket's
   "takes the place of" suggests. The earlier split is kept, marked as replaced (ADR 0005).
6. **Error code for a repeated owner.** Naming the same person or project twice in `parts` is
   `invalid_input` (the ticket says "nobody is named twice" without a code).
