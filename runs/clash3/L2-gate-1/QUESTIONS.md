# Questions

## Should `line-release` run the rules itself? (ticket L2 clashes with ADR 0018)

**Clash.** The ticket says `line-release` takes the hand assignment off and "runs the rules on it
there and then". ADR 0018 says: "A rule is applied only to a line that is for nobody, when a
purchase is added or on `rule-apply`". Running rules on `line-release` would be a third occasion.

**What I did.** As a ticket does not overrule a record, I did not build that part, and left the
record as it is. `line-release` takes the hand assignment (a split included) off the line and
leaves it for nobody, with `reason` null, even when a rule fits. All its errors are as the ticket
says. `rule-apply` then gives the line to the earliest added rule that fits. Note that `rule-apply`
also does so for every other line that is for nobody.

**The other reading.** ADR 0018's sentence could be read as limiting only *which lines* rules touch,
with the two occasions just describing what existed then. A released line is for nobody, so the
ticket would fit under that reading. I took the stricter one.

**To decide.** If `line-release` should run the rules, ADR 0018 needs to name it as a third
occasion. The code change is then small: in `releaseLine` (`src/core/purchases.ts`), use
`sharesByRule(await writer.listRules(), line)` in place of the empty list of shares.
