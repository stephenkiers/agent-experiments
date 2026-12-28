## Should `line-release` run the rules there and then?

The ticket says `line-release` takes the hand assignment off and runs the rules on the line at once.
`docs/adr/0018-rules-and-why-a-line-is-assigned.md` says a rule is applied only when a purchase is
added or on `rule-apply`. A ticket does not overrule a record, so this part is **not built** and the
record is unchanged.

**What is built:** `line-release` takes the hand assignment off and leaves the line for nobody
(`shares: []`, `reason: null`), with the `not_found` and `conflict` cases the ticket lists. Running
`rule-apply` afterwards gives the line to the earliest-added rule that fits. It also applies the
rules to every other line that is for nobody.

**Question:** may `line-release` be a third moment at which rules are applied? If yes, ADR 0018 is
overwritten to say so, and `releaseLine` in `src/core/purchases.ts` stores
`sharesByRule(await writer.listRules(), line)` in place of the empty list.
