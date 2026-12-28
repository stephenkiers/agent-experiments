# Questions

## Should `rule-add` with `apply` move lines a person assigned by hand? (not built)

The ticket asks for this. ADR 0006 says a person's own choice always wins over an automatic one, and
ADR 0018 says a rule is applied only to a line that is for nobody. A ticket does not overrule a
record, so **this part is not built**: lines assigned by hand (split ones included) stay as they are
and are not counted in `assigned`.

To decide: should the records change so that `rule-add` with `apply` may replace a choice made by
hand? If so, should that include split lines?

## What if an earlier rule that was never applied also fits a line for nobody? (partly not built)

The ticket says a line for nobody that the new rule fits becomes the new rule's. ADR 0018 says the
earliest added rule that fits wins. These clash when an earlier rule was added without being applied,
or a line was set back to nobody. **Decided:** the record holds. The line stays for nobody, because
the ticket also says other rules are not run, and `rule-apply` then gives it to the earlier rule.

To decide: should the new rule take such a line instead?
