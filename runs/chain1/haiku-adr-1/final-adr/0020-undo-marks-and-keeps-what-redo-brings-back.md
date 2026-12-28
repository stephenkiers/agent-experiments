# 0020 Undo marks a purchase, a return or a rule as undone; redo brings it back

A purchase, a return or a rule can be undone. Undo is not a delete (ADR 0005): every undo and every
redo is kept as a row in `undo_events`, with the kind, the id, the time and, for an undo, the
`why`. What is undone now is the latest row of each thing (the view `undo_now`).

What undone means:

- a purchase is left out of every list and total, of `rule-apply`, `rule-suggest`, and of the
  copy check (a later purchase is never a copy of it). `purchase-get` still prints it, with
  `"undone": true`. `purchase-list` shows undone purchases only with `include_undone`;
- a return does not count in its line's `returned`, its purchase's `returned`, or the totals. Its
  amount is free to be returned again. Bringing it back again is refused when that would take the
  line past its amount;
- a rule is left out of `rule-list`, `purchase-add` and `rule-apply`. Lines it gave before keep
  their owner and their reason.

An undo of a thing that is undone, or a redo of a thing that is not, is `conflict`. An unknown
thing (or a removed purchase) is `not_found`. `undo-list` prints what is undone at the moment, in
the order each was undone.
