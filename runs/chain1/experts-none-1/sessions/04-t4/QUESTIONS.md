# Questions left open by T4

- **Is `null` the same as leaving a filter out?** No. Only a field that is not there is left out;
  `null`, like any other wrong type, is `invalid_input`.
- **What else is refused as `text`?** Besides `""`, a NUL character or half of a surrogate pair,
  which the engine could not have stored. A text of spaces is allowed and searched for as it is.
- **How far does "capital and small letters count as the same" go?** Both sides are lowercased,
  and the two small Greek sigmas are treated as one. Accents and other spellings stay distinct:
  `e` does not find `é`, and `ss` does not find `ß`.
- **May different lines satisfy different filters?** Yes. With `text`, `person` and `unassigned`
  given together, one line may pass each.
- **Does `purchase-count` check `offset` and `limit`?** No. It does not take them, so they are
  ignored like any field a command does not know.
