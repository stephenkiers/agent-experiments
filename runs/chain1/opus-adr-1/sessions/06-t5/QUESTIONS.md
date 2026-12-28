# Questions

Left open by the ticket on rules (T5), with what was decided for now.

1. **Does a `line-split` with a single part count for `rule-suggest`?** Yes. The ticket says "one
   share; split lines do not count". Such a line has one share and is wholly for one, by hand, so it
   counts like a `line-assign`. A line with two shares never counts, even when one of them is `0.00`.
2. **Are spaces around a rule's `match` part of it?** Yes. The rule is kept and printed as given, and
   `" oat"` does not fit `"Oat milk"`, just as a search for it would not find that line.
3. **May the same rule be added twice, or two rules with the same `match`?** Yes. The one added first
   wins, so the later one does nothing.
4. **Do lines of a purchase that looks like a duplicate count?** Yes, for `rule-apply` and
   `rule-suggest`, until a person removes the purchase with `duplicate-resolve`.
5. **May a search change slightly?** Rules and `purchase-search` share one idea of capital and small
   letters. The letter `İ` did not match its own small form there; now it does. It is the only letter
   that changed.
