# 0011 A line has one current assignment, and its past assignments are kept

Who or what a line is for is a series of assignments. Exactly one is current for a line at a time.
The current one is either one owner (a person or a project), nobody (set on purpose), or a split: a
list of parts, each naming one person or one project with its share of the line (ADR 0014). When a
person changes it (`line-assign`, `line-split`, or the `for` given at `purchase-add`), the current
one is marked with when it was replaced and kept, and a new one is written with why it was set. A
line with no assignment has never been given an owner. An assignment with neither person nor project
and not split records that the line is for nobody, set on purpose. Totals and shares use only the
current assignment.
