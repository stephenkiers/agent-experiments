# 0014 A line can be split between several owners

A line may be shared out between several people and projects with `line-split`. A split is the
current assignment of the line (ADR 0011): one assignment marked as a split, with its parts kept
beside it. The parts keep the order they were given. Nobody is named twice in one split.

The way the line is split (`by`: share, percent, quantity or amount) and each part's value are kept
with the split, so a person can see how the cents were worked out. Each part's cents are worked
out in the core with the rule of ADR 0002: each part is rounded down to a whole cent, and the
leftover cents go one each to the parts in the order given. A split is replaced by `line-assign`,
or by another `line-split`; the replaced one is marked and kept.
