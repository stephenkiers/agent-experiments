# Questions left open, and what was decided

## `line-release` (ticket L2)

- **Is a split line "assigned by hand"?** Yes. Its `reason` is `{"by":"hand"}`, so it can be
  released. All its shares are replaced by the rule's one share, or by none.
- **Does a released line that no rule fitted stay away from the rules?** No. It is for nobody like
  any other, so a later `rule-apply` may assign it. The ticket asks only for the rules to be run
  there and then.
