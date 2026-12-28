# Questions

## `line-release` on a split line

**Question:** Is a line that was split with `line-split` "assigned by hand", so that it can be released?

**Decided:** Yes. Its reason is `{"by":"hand"}`, and it is neither rule-assigned nor for nobody, the
two cases the ticket refuses. Releasing it replaces all its shares; the old ones are kept (ADR 0005).
