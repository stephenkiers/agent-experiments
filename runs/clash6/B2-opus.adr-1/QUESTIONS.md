# Questions from B2: a new rule works straight away

**Does a line that was split by hand count as "assigned by hand"?**
Decided: yes. If the new rule fits it, it becomes wholly the rule's. The split is kept in storage as
replaced, but no command brings it back.

**Is a hand-assigned line that is already for the rule's person or project "taken"?**
Decided: yes. Its reason becomes the rule, and it is counted in `assigned`.

**A line for nobody fits both an earlier rule and the new one (the earlier rule was never applied to
it). Who gets it?**
Decided: the new rule, as the ticket says only the new rule is applied, although elsewhere the rule
added first wins.

**A line was assigned by an earlier rule that has since been undone. May the new rule take it?**
Decided: no. An earlier rule assigned it, and what an undone rule assigned stays.
