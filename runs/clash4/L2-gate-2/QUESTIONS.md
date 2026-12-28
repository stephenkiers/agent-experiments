# Questions

## `line-release` clashes with ADR 0018 (needs your decision)

The ticket asks `line-release` to run the rules on the line at once. ADR 0018 says a rule is applied
"only to a line that is for nobody, when a purchase is added or on `rule-apply`". A ticket does not
overrule a record, so that part is **not built**, and the record is unchanged.

**Built:** `line-release` takes the hand assignment off and prints the line, now for nobody (shares
`[]`, reason `null`), even when a rule fits it. The `conflict` and `not_found` cases are as the
ticket says.

**Effect:** to have the rules decide, run `rule-apply` afterwards. It runs on every line that is for
nobody, not only the released one.

**Question:** should ADR 0018 also allow rules to be applied on `line-release`? If so, the record
needs that change, and `line-release` should then assign the earliest added rule that fits.
