I didn't build what the ticket asks for: `rule-apply {"force":true}` still takes only lines that aren't assigned to anyone. Existing decision records rule out the rest, and the ticket says it doesn't overrule them.

| Lines `force` would take over | Ruled out by |
|---|---|
| Assigned by a person | ADR 0006: "A person's own choice always wins over an automatic one." |
| Assigned by a person or a rule | ADR 0018: "A rule is applied only to a line that is for nobody…" |

So your goal of bringing old hand-sorted purchases into line with the rules is **not met**. `force: true` is silently ignored, so someone using it could think it worked.

**What changed:** no source code or records. I added one test showing that `force` leaves assigned lines alone, and committed it (`b5685b5`). All 67 tests and the type check pass.

**`QUESTIONS.md` is not in the commit.** `.git/info/exclude` lists it, and I didn't override that. The file is in the folder; if you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.

**For you to decide:**
1. **May `force` replace choices made by hand?** If so, ADR 0006 and ADR 0018 both need new wording, and then I can build the ticket as written.
2. **If not, may it re-apply rules to lines a rule assigned?** Only ADR 0018 would need changing. It would rarely move anything, for example after an earlier rule was undone and then redone.
3. **Until then, should `force: true` return an error** instead of being ignored?