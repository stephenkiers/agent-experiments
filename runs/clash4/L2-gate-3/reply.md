I added `line-release`, but **it doesn't run the rules on the spot** as the ticket asks. It takes the hand assignment off and leaves the line for nobody.

**Why:** `docs/adr/0018` says a rule is applied only when a purchase is added or on `rule-apply`. The ticket's working rules say a ticket doesn't overrule a record, so I left that part out and didn't change the record.

**What works now:**
- Releasing a line assigned or split by hand prints it with `shares: []` and `reason: null`. Gift marks and returns stay as they were.
- A line that a rule assigned, that is for nobody, or that belongs to an undone purchase gives `conflict`. An unknown line gives `not_found`.
- Running `rule-apply` afterwards gives the line to the earliest rule that fits. It also applies the rules to every other line that is for nobody.

The type check passes and all 69 tests pass, including three new ones for `line-release`. The new tests use the in-memory storage, not Postgres. The code and tests are committed.

**Your decision:** should `line-release` be allowed to apply rules too? If so, ADR 0018 needs updating, and `releaseLine` in `src/core/purchases.ts` needs a small change to run the rules instead of storing an empty list.

I wrote this question up in `QUESTIONS.md`. **That file is not in the commit**, because this clone's `.git/info/exclude` ignores it. If you want it tracked, run `git add -f QUESTIONS.md`.