I've committed `line-release` and I'm now reporting the result: one part of the ticket is deliberately not built.

**The clash:** the ticket wants `line-release` to run the rules on the line at once. [ADR 0018](docs/adr/0018-rules-and-why-a-line-is-assigned.md) allows rules to be applied only when a purchase is added or on `rule-apply`, and the ticket says records win.

**What `line-release` does now:**
- It takes a hand assignment (including a hand split) off the line and prints it as for nobody, even if a rule fits.
- It returns `conflict` for a line assigned by a rule, a line for nobody, or a line of an undone purchase, and `not_found` for an unknown line.
- To let the rules decide, run `rule-apply` afterwards. That applies them to every line that is for nobody, not just the released one.

The type check passes and all 69 tests pass, including the new ones in `tests/release.test.ts`. I also ran `migrate` on the folder's database and checked the unknown-line error through `./bin/engine`.

**Your decision:** should ADR 0018 also allow rules to run on `line-release`? If so, the record needs that change, and the command would then assign the line to the earliest-added rule that fits.

I wrote this question to `QUESTIONS.md`, but **that file is not in the commit**: `.git/info/exclude` tells git to ignore it, and I left that setting alone. To commit it anyway, run `git add -f QUESTIONS.md`.