T2 is done and committed as `9241204` on branch `t2`. `line-split` works as the ticket describes, and the full test suite passes (22 of 22).

**What changed**
- **Storage:** a new `line_shares` table holds one row per part, in the order given. `migrate` creates it on existing databases too.
- **`line-split`:** accepts all four `by` modes (`share`, `percent`, `quantity`, `amount`). It validates the input, rounds each part down to a cent, and hands the leftover cents out from the first part. Any failure leaves the line unchanged.
- **`line-assign`:** now clears any split on the line.
- **Reads:** `purchase-get`, `purchase-list` and `totals` show and count the shares. `people + projects + unassigned` still equals `total`.

**Checks**
- Typecheck is clean.
- I ran every example in the ticket through the CLI: 6.67/3.33, 3.34/3.33/3.33, 6.67/3.33 by quantity, 0.03/0.02, 0.01/0.00. All match.
- I added end-to-end tests for the splits, the failure cases and `line-assign` replacing a split.

**Decisions I made** (also in `QUESTIONS.md`)
- Validation order is: input shape first, then the line lookup, then the sums, then the people and projects.
- A split with one part is allowed, since the ticket says "at least one part".
- Duplicate checks compare the person or project id only.

**Things to know**
- `QUESTIONS.md` is not committed. Git ignores it because `.git/info/exclude` lists it. I did not change that setting. If you want it in the repo, remove that line from `.git/info/exclude` and commit the file.
- The sandbox blocked an `npm` network call to the registry during `npm test`. It doesn't affect the tests, which all pass.