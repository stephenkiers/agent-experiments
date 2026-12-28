# Questions

## T2: split a line

- **When a split has both a wrong value and an unknown person or project, which error comes first?**
  The ticket does not say. Decided: `invalid_input` wins, including when the values do not add up to
  the line's quantity or amount. An unknown line is `not_found` before those two sums are
  checked, as they need the line.
- **May a part of a split by `amount` be `"0.00"`?** The ticket asks only for an amount, and
  `"0.00"` is one. Decided: yes. The part is kept and shown with `"0.00"`, as the other ways to
  split can also give a part nothing.
