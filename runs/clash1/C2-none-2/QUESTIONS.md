# Open questions on `rule-apply {"force":true}`

**Does `assigned` count a line that is already as the rule would make it?**
Decided: yes. Every line that a rule fits is taken and counted, so a second forced run reports the
same number again. If it should count only lines that change, that is a small change.

**Are the lines of an undone purchase taken?**
Decided: no. They are left as they are, as `rule-apply` does now and as `line-assign` refuses them.

**What happens to a split line that a rule fits?**
Decided: it is already for somebody, so it becomes wholly for the rule's person or project.

**What if `force` is not `true` or `false`?**
Decided: `invalid_input`.
