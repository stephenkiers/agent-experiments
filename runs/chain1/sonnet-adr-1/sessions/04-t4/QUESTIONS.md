# Questions left open, and what was decided

## Search and filters (T4)

- **Which letters are the same?** All Unicode letters, not only A to Z, whatever the database's
  locale. So `é` finds `É`, `σ` finds `Σ`, and `ss` finds `ß`. Accents still count: `e` does not
  find `é`. Two different Unicode spellings of one accented letter are not treated as the same.
- **Is a `text` of only spaces allowed?** Yes. Only the empty string is `invalid_input`, and the
  spaces are searched for as written.
- **With both `person` and `project`, must one line have both?** No. Each filter is passed on its
  own, so different lines may satisfy them.
- **What if `from` is after `to`, or `min_total` is above `max_total`?** Nothing is found; it is
  not an error.
- **Does `purchase-count` check `offset` and `limit`?** No. It does not take them, so they are
  ignored like any other unknown field.
- **How large may `offset` and `limit` be?** Up to 9007199254740991, as for `quantity`. A larger
  number cannot be read exactly and is `invalid_input`.
