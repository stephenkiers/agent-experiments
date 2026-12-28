# Questions for a person

## Should `line-release` run the rules? (L2 clashes with ADR 0018)

The ticket asks `line-release` to take the hand assignment off a line and run the rules on it there
and then. `docs/adr/0018-rules-and-why-a-line-is-assigned.md` says: "A rule is applied only to a
line that is for nobody, when a purchase is added or on `rule-apply`". Running rules on release
would be a third occasion, and a ticket does not overrule a record.

**Decided:** `line-release` takes the hand assignment off and prints the line, which is then for
nobody, even when a rule fits it. The rules are not run. ADR 0018 is unchanged.

Until this is decided, `rule-apply` afterwards gives the released line to the earliest rule that
fits. It also applies the rules to every other line that is for nobody.

**To decide:** may `line-release` apply rules too? If so, ADR 0018 needs to name it as a third
occasion, and `releaseLine` in `src/core/purchases.ts` needs to use `sharesByRule` with the stored
rules in place of the empty list of shares, with tests to match.
