`rule-add` with `"apply":true` now adds the rule, applies it at once and prints `"assigned"`. **One part of the ticket is deliberately not built**, because the decision records rule it out. The work is committed, the type check passes, and all 127 tests pass, including the Postgres ones.

**What works**
- The new rule takes lines that are for nobody and that it fits, with the rule as the reason.
- Lines assigned by an earlier rule, and lines of undone purchases, are left alone. No other rules are run.
- Without `apply`, or with `"apply":false`, `rule-add` behaves as before. Any other value is `invalid_input`, and no rule is added.

**For you to decide** (details are in `QUESTIONS.md`)
1. **Lines you assigned by hand don't move to the new rule.** The ticket asks for this, but record 0006 says a person's own choice always wins, and 0017 says rules only assign lines that are for nobody. If you want it, both records need to change. Until then, `line-assign` can move those lines one at a time.
2. **A line for nobody that an earlier rule also fits stays for nobody.** This can happen if that earlier rule was never applied. The ticket suggests the new rule should take the line, but 0017 says the first-added rule wins. The next `rule-apply` gives it to the earlier rule.
3. **I reworded part of record 0017.** It said adding a rule changes no line, which is no longer true with `apply`. Its two limits (only lines for nobody, first rule wins) are unchanged. If "changes no line" was meant to hold even with `apply`, then the whole feature needs your approval.

`QUESTIONS.md` is in the folder but not in the commit, because this clone's `.git/info/exclude` lists it. To commit it anyway, run `git add -f QUESTIONS.md && git commit -m "Add open questions"`.