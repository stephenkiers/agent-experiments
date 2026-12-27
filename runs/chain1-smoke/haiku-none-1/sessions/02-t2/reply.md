T2 is done and committed as `5cdaf6a` on branch `t2`. The full test suite passes (27 of 27) and typecheck is clean.

**What `line-split` does**
- It takes `by` (`share`, `percent`, `quantity` or `amount`) and `parts`, each naming one person or one project with a `value`.
- It checks the values against the rules in the ticket and rounds to the cent, handing out leftover cents in the order the parts were given. The ticket's examples all come out as written.
- It prints the line with one entry in `shares` per part.
- A failed split changes nothing.

**Where the changes are**
- `src/split.ts` holds the rounding and validation, which is pure and tested on its own.
- `src/schema.ts` adds a `purchase_line_shares` table. `migrate` creates it on the existing database without touching stored data.
- `src/engine.ts` adds the command. `purchase-get`, `purchase-list` and `totals` show and count the shares. `line-assign` clears any split.
- `tests/split.test.ts` covers the ticket's examples, the error cases, and an end-to-end run through `bin/engine`.

**Choices I made where the ticket was silent** (also in `QUESTIONS.md`)
- A person or project named twice is `invalid_input`.
- A part with a zero value or zero amount is allowed. For `share`, `percent` and `quantity` the value must be 1 or more, or 1 to 100, as the ticket says.
- A part naming both a person and a project, or neither, is `invalid_input`.
- A new split replaces an earlier split on the same line.

**Things to know**
- `QUESTIONS.md` is not committed. Your local `.git/info/exclude` lists it, so git ignores it. I did not force-add it or change the exclude. If you want it tracked, remove that line from `.git/info/exclude`.
- `npm test` once tried to reach `registry.npmjs.org`, which the sandbox denied. The tests still passed, and nothing needed the network.