# Questions

## Lines assigned by hand are not moved by `rule-add` with `apply` (not built)

The ticket asks that a line a person assigned by hand before, and that the new rule fits, move to the
new rule's person or project. `docs/adr/0006` says a person's own choice always wins over an automatic
one, and `docs/adr/0017` says a rule assigns a line only when it is for nobody. A ticket does not
overrule a record, so this part is not built: lines assigned or split by hand stay as they are.

**For you to decide:** should adding a rule with `apply` be allowed to replace choices made by hand?
If so, 0006 and 0017 need to change. Until then, `line-assign` moves such a line one at a time.

## A line for nobody that an earlier rule also fits

This happens when an earlier rule was added without `apply` and `rule-apply` has not been run since,
or a line was set to nobody. The ticket says the new rule takes every line for nobody that it fits.
`docs/adr/0017` says the first-added rule wins among those that fit, and the ticket also says other
rules are not run. **Decided:** the line stays for nobody, is not counted in `assigned`, and goes to
the earlier rule at the next `rule-apply`.

**For you to decide:** should the new rule take such a line instead? That would change 0017.

## `docs/adr/0017` was reworded for `apply`

It said that adding a rule changes no line, and that rules assign only on `purchase-add` and
`rule-apply`. I read `apply` as asking for the rule to be applied, which the record's limits (only
lines for nobody, first rule wins) still govern. Those limits are unchanged; only the sentences about
when a rule assigns were updated. If you meant "adding a rule changes no line" to hold even when the
caller asks for `apply`, this feature needs your decision too.
