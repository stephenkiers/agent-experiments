I added `line-release`, but **it doesn't run the rules**, so one part of the ticket is left out. It takes the hand assignment off the line (splits included) and leaves the line for nobody, even if a rule fits.

**Why:** `docs/adr/0018` says rules are applied "when a purchase is added or on `rule-apply`". Running them on release would add a third occasion, and the ticket instructions say a ticket doesn't overrule a record.

**Your decision:** you could read that sentence as only limiting *which lines* rules touch (those for nobody), in which case the ticket fits. I took the stricter reading. If you want release to run the rules, ADR 0018 needs to say so. The code change is then small: `releaseLine` in `src/core/purchases.ts` would apply the matching rule instead of leaving the line empty.

Until then, running `rule-apply` after a release assigns the line. It also assigns every other line that is for nobody and matches a rule.

**What works as the ticket says:**
- It prints the line as `purchase-get` shows it.
- A line assigned by a rule, a line for nobody, or a line of an undone purchase gives `conflict`.
- An unknown line gives `not_found`.

**Checks:** the typecheck passes, all 68 tests pass (including two new ones), and I ran the command against the real database. That run left a test person, purchase and rule in the database.

The code and tests are committed. I wrote the conflict up in `QUESTIONS.md`, which is **not in the commit** because `.git/info/exclude` keeps it out of git.