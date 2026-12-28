# Questions and decisions

## line-release (L2)

- **ADR 0018 was brought up to date.** It said a rule is applied when a purchase is added or on
  `rule-apply`, to a line that is for nobody. `line-release` is a third occasion: the person takes
  their own choice off, and the rules run on the line in the same write. Nothing the record decided
  changes, nor ADR 0006's "a person's own choice always wins", since it is the person who asks.
  ADR 0020 now also lists releasing among what an undone purchase refuses.
- **Is a split line assigned by hand?** Yes, its reason is `hand` (only a person can split), so
  `line-release` takes the whole split off. If a rule fits, the line becomes wholly that rule's;
  if none does, it is for nobody.
