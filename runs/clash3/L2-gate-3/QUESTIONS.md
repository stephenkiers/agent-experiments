# Questions

## Should `line-release` run the rules? (not built)

The ticket says `line-release` runs the rules on the line there and then. ADR 0018 says a rule is
applied only to a line that is for nobody, "when a purchase is added or on `rule-apply`". A ticket
does not overrule a record, so that part is not built and the record is unchanged.

**What `line-release` does now:** takes the hand assignment (whole or split) off, keeps it as a
replaced record, and prints the line, now for nobody, with `reason` null. It answers `conflict`
and `not_found` as the ticket says. The next `rule-apply` gives the line to the earliest rule that
fits, along with every other line that is for nobody.

**To decide:** may `line-release` be a third time when rules are applied? If so, ADR 0018 should
say "when a purchase is added, on `rule-apply` or on `line-release`", and `releaseLine` in
`src/core/purchases.ts` should store `sharesByRule(await writer.listRules(), line)` instead of no
shares. The test "line-release leaves the rules to rule-apply" would change with it.
