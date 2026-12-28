# 0018 Rules give lines with no owner to a person or project, and say why

A rule is a text (`match`) and the person or project it gives lines to. A line fits a rule when
its description contains the match, without regard to capitals. A rule is never removed (ADR 0005).

A rule is used in two places, and only on lines that are for nobody:

- `purchase-add` (and so `receipt-read`): a line with no `for` takes the earliest-added rule that fits.
- `rule-apply`: every stored line that is for nobody (no assignment, or set to nobody by hand) and
  that a rule fits is given to the earliest-added rule that fits. All of its changes are made in
  one step, so either all lines are assigned or none is.

A line a person gave by hand (`for`, `line-assign`, `line-split`) is never touched by a rule. A line
a rule gave is replaced by a person's choice at once.

Each line's `reason` is worked out from its current assignment (ADR 0006):

- `null`: the line is for nobody;
- `{"by":"hand"}`: a person gave it, wholly or split;
- `{"by":"rule","rule":"<rule id>"}`: the rule with that id gave it.

`rule-suggest` reads only lines whose reason is `hand` and that are wholly for one owner. A
description is suggested when at least 3 such lines share it (case and spaces at the ends ignored),
they all go to one owner, and no existing rule fits it. Suggestions change nothing.
