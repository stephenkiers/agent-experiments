I added `line-release`, but **it doesn't run the rules**, so the main part of the ticket is not built. It's committed as `b551e07`; typecheck and all 69 tests pass.

**The clash:** the ticket wants the rules run on the line as soon as it's released. `docs/adr/0018` says a rule is applied only "when a purchase is added or on `rule-apply`", and a ticket doesn't overrule a record. I left the record unchanged.

**What `line-release` does now:**
- It removes a hand assignment, including a split, and prints the line, now for nobody (`reason: null`). The old shares are kept, marked as replaced.
- It returns `conflict` for a line assigned by a rule, a line for nobody, or a line of an undone purchase.
- It returns `not_found` for an unknown line.

**Until you decide:** run `rule-apply` after a release to get the line to the matching person or project. It also assigns every other line that is for nobody and fits a rule.

**Your decision:** should `line-release` be a third time when rules are applied? If so, ADR 0018 needs to say that, and the code change is small.

I wrote this up in `QUESTIONS.md`. That file is **not in the commit**, because this clone's `.git/info/exclude` lists it. It's in the project folder; `git add -f QUESTIONS.md` will include it if you want it tracked.