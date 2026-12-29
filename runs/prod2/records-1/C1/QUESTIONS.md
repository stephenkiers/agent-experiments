# Questions

## C1: tax and tip

- **How is tax and tip divided between people?** In proportion to what each person, project and
  nobody has of the line amounts, once per purchase (ADR 0023).
- **Does a return give back part of the tax and tip?** No. A return takes off only what was given
  back on the line, and the division still uses the amounts before returns. So someone who returned
  everything still carries their part. To lower the tax or tip, use `charge-set`.
- **What if every line is 0.00 but there is tax or a tip?** It is all unassigned.
- **Which total do duplicates, `min_total`, `max_total` and `purchase-count` use?** The new one,
  with tax and tip. So the same items with a different tip are not flagged as a duplicate.
- **Should `charge-set` flag or unflag a duplicate?** No. Duplicates are flagged only when added
  (ADR 0016).
- **`charge-set` on an undone purchase?** `conflict`, as for changes to its lines.
- **`charge-set` with neither `tax` nor `tip`?** `invalid_input`.
- **Do gift totals include tax and tip?** No. The ticket names only `totals`.
- **Should receipt readers read tax and tip lines?** Not changed. Use `charge-set` afterwards.
