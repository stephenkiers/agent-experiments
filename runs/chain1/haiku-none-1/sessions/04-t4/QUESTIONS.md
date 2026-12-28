# Questions and decisions (T4: search and filters)

Decisions taken while building T4, for the person to confirm:

- **Whitespace-only `text`.** The ticket says an empty `text` is `invalid_input`. I only reject the
  zero-length string. `"  "` is searched as literal spaces, so it matches only text with spaces in it.
  If "blank" should also be rejected, it is a one-line change in `parseFilters`.
- **`null` values.** A filter given as `null` (for example `"from": null`) is `invalid_input`, not
  "absent". Only a missing field counts as not given.
- **`person` and `project` together.** Both may be given. A purchase must then have a line for that
  person and a line for that project; they are checked independently, as the ticket's table reads.
- **Case folding.** Case is ignored with JavaScript `toLowerCase()`, which covers ordinary Unicode
  letters but not every locale rule.
- **Order of results.** `purchase-search` returns purchases in the same order as `purchase-list`
  (date, then order added), and `offset`/`limit` apply to that order.
