# 0017 Rules assign only what is for nobody

A rule assigns a line when the purchase is added, or when `rule-apply` is run, and only when the line
is for nobody at that moment. Adding a rule changes no line. Among the rules that fit, the one added
first wins. This is decided in `src/core/rules.ts`, for every command that uses rules. A rule
that is undone is left out, but what it assigned stays, with its reason.

The reason a line is for whom it is for is kept with its shares: a share that a rule made holds the id
of that rule, and one that a person made holds none. So the reason is replaced together with the
shares, and the one that was replaced is kept with them. A line without shares has no reason.

Suggested rules are worked out from the stored lines each time they are asked for, in
`src/core/suggested-rules.ts`, and are not stored. Only what people did by hand counts, so that rules
do not confirm themselves.

Which letters count as the same is decided in `src/core/fold-case.ts`, for rules and searches alike. A
text and its small letters always count as the same, so a suggested rule fits the lines it came from.
