T5 is done and committed as `e14d24e`. All 51 tests pass: the 41 existing ones and 10 new ones in `test/rules.test.ts`. The typecheck is clean.

**What's in place**
- **Rules:** `rule-add`, `rule-list`, `rule-apply` and `rule-suggest`, backed by a new `rules` table.
- **Assignment:** `purchase-add` (including `receipt-read`) gives lines with no `for` to the earliest rule that fits. A hand assignment always replaces a rule. `line-assign` with nobody makes the line unassigned again.
- **Reasons:** every line carries `reason`: `null`, `{"by":"hand"}` or `{"by":"rule","rule":<id>}`. Split lines are recorded as by hand.
- **Migration:** `migrate` adds the new column and table, and marks existing owned lines as by hand. I ran it twice on the project database and it's ready to use.

**Choices I made where the ticket was open** (also written to `QUESTIONS.md`)
- A suggestion's "no rule fits" check runs against the group's normalised description.
- A rule's `match` is stored as given and not trimmed, so surrounding spaces count when fitting.
- Suggestion ordering is plain code-unit order on the lower-case text.

**Things you should know**
- `QUESTIONS.md` is matched by a git ignore rule. I force-added it, because earlier commits tracked it. The commit before mine ("Uncommitted work") deleted the old file, which held the T4 decision on returns against split lines. I recreated it fresh, so if the old content matters, restore it from history.
- `npm test` triggered a blocked connection to the npm registry in the sandbox. The tests still ran and passed.