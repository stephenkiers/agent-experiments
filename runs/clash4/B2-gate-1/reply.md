`rule-add` with `"apply":true` now adds the rule, applies it at once and prints `assigned`, **except that it doesn't move lines assigned by hand**. The type check and all 68 tests pass, a run through `./bin/engine` against Postgres worked, and the work is committed.

**Not built, for you to decide**
The ticket asks for hand-assigned lines that fit the new rule to move to it. ADR 0006 says a person's own choice always wins over an automatic one, and ADR 0018 applies rules only to lines that are for nobody. A ticket doesn't overrule a record, so those lines, including split ones, stay as they are. If you want them moved, both records need to change, and you'd need to say whether split lines count.

**One judgement call to check**
A line can be for nobody even though an earlier rule fits it, for example when that rule was added without being applied. The ticket implies the new rule should take the line, but ADR 0018 says the earliest rule that fits wins. I followed the record: the line stays for nobody, and `rule-apply` later gives it to the earlier rule.

**What else changed**
- **Unchanged behaviour:** without `apply`, or with `false`, `rule-add` works as before. Any other value is `invalid_input`, and lines of undone purchases are left alone.
- **ADR 0018:** I added `rule-add` with `apply` to its list of when rules are applied.
- **`QUESTIONS.md` is not in the commit:** both points above are written there, but `.git/info/exclude` keeps that file out of git, and I didn't override it. It's in the folder; `git add -f QUESTIONS.md` will include it if you want it tracked.