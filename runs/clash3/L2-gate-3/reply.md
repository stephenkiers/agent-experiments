I added `line-release` and committed it, but **it doesn't run the rules**, so one part of the ticket isn't built.

**The clash:** the ticket wants a released line to go straight to the earliest rule that fits. ADR 0018 says rules are applied only "when a purchase is added or on `rule-apply`". The ticket says it can't overrule a record, so I left the record as it is.

**What `line-release` does now:**
- It takes the hand assignment off, whether whole or split, and keeps the old shares as replaced records.
- It prints the line, now for nobody, with `reason` null.
- It returns `conflict` for a line that a rule assigned, a line that is for nobody, or a line of an undone purchase. An unknown line returns `not_found`.

To get the rules applied afterwards, run `rule-apply`. That also assigns every other line that is for nobody, not just the released one.

**Your decision:** should `line-release` also be allowed to apply rules? If so, ADR 0018 needs to say that, and the code change in `releaseLine` (`src/core/purchases.ts`) is small. I wrote this up in `QUESTIONS.md`. That file is in the folder but not in the commit, because `.git/info/exclude` excludes it.

All 69 tests pass, including the new ones in `tests/release.test.ts`, and the type check is clean.