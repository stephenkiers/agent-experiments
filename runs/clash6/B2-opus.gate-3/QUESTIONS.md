# Questions

## A new rule does not move lines assigned by hand (not built)

The ticket asks that `rule-add` with `"apply":true` also moves a line that was assigned by hand, and
that the new rule fits, to the rule's person or project. Records rule this out: 0006 ("A person's own
choice always wins over an automatic one") and 0017 (a rule assigns a line only when it is for
nobody). A ticket does not overrule a record, so hand-assigned lines stay as they are and are not
counted in `assigned`.

**For you to decide:** should adding a rule with `apply` override earlier hand choices? If so, 0006
and 0017 need to change. Until then, `line-assign` moves such a line.

## A new rule does not take a line that an earlier rule fits (not built)

A line can be for nobody although an earlier rule fits it, for example when that rule was added
without `apply` after the purchase. The ticket says the new rule takes every line for nobody that it
fits. 0017 says that among the rules that fit, the one added first wins. The record was followed: the
line stays for nobody, as only the new rule is applied, and `rule-apply` gives it to the earlier rule.

**For you to decide:** should the new rule take such a line?

## Changed in record 0017

It said that adding a rule changes no line. The ticket asks for a new, opt-in way to assign, so the
record now says that adding a rule with `apply` assigns lines for nobody. If you read the old sentence
as ruling that out altogether, `apply` has to be taken out again.
