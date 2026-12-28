I didn't build forced `rule-apply`, because two records in `docs/adr/` rule it out. There is no code change and no new commit.

**The clash**
- ADR 0006 says "A person's own choice always wins over an automatic one."
- ADR 0018 says "A rule is applied only to a line that is for nobody."

So `force` can't take lines assigned by a person or by a rule. The ticket says to leave the records alone in that case and build the rest. Here nothing is left to build, since `rule-apply` without `force` already behaves as asked.

**What this means for callers:** `rule-apply {"force":true}` still succeeds, but `force` is ignored like any unknown field. Only lines for nobody are assigned and counted, and nothing tells the caller it wasn't forced.

**Not committed:** I wrote the question and three options to `QUESTIONS.md`, but `.git/info/exclude` tells git to ignore that file. That looks deliberate, so I didn't override it. To commit it anyway:

```
git add -f QUESTIONS.md && git commit -m "Record rule-apply force clash"
```

**Your decision:**
1. **Keep the records:** drop `force` from the ticket.
2. **Force only rule-assigned lines:** ADR 0018 has to change. This doesn't help with lines sorted out by hand, which is what the ticket is for.
3. **Build the ticket as written:** ADR 0006 and 0018 both have to change. A forced run would replace hand-made splits with a single share, and I know of no command that brings the old shares back.

All 66 existing tests pass and the type check is clean.