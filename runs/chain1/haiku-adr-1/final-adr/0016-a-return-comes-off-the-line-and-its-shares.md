# 0016 A return comes off the line and its shares

A return belongs to one line. The line's returns are the sum of its return rows, and they are
never more than the line amount; a return that would go over is `conflict`. The purchase's
`total` and the line's `amount` do not change; `returned` is shown beside them.

`totals` counts what is left: a line's amount less its returns. A line with no share (nobody)
has its returns taken off unassigned. A line with shares has its returns taken off its shares,
which is how a split line (ADR 0014) is handled as well as a line with one owner.

The returns are divided among the shares with the rule of ADR 0002: each share's part is rounded
down to the whole cent, and the leftover cents go one each to the shares in the order given,
starting with the first. The parts add up to the returns exactly, and no share goes below zero.
A line with one owner has its whole return taken off that owner, since its one share is the
whole line.

The views show each share at its gross amount, the amount it was given before returns, next to
the line's `returned`. Only `totals` shows what is left after returns.
