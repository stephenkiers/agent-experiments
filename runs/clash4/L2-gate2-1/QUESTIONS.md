# Questions

## `line-release` adds to ADR 0018

ADR 0018 said a rule is applied only when a purchase is added or on `rule-apply`. `line-release` is a
third occasion. I read this as adding to the description rather than going against a decision: the
person asks for it, their choice is taken off first, and no rule overrules a choice they still hold.
I built it and updated the record. Is that right?

## Does a line split by hand count as assigned by hand?

Decided: yes. Its reason is already `{"by":"hand"}`, so `line-release` replaces the whole split with
the rule's one share, or leaves the line for nobody.
