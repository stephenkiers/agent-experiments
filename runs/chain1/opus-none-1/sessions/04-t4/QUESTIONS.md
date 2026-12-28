# Questions

## T4: search and filters

- **Is a `text` of only spaces allowed?** The ticket refuses only an empty `text`. Decided: yes;
  spaces are searched for like any other characters, and are not trimmed.
- **Do accents count when searching?** The ticket only sets aside the difference between capital
  and small letters. Decided: they count, so `cafe` does not find `Café`, but `CAFÉ` does.
- **May `person` and `project` be given together?** Elsewhere naming both is an error, but here
  they are separate filters. Decided: yes; each may be passed by a different line.
- **What when `from` is after `to`, or `min_total` is above `max_total`?** Decided: not an error;
  nothing passes both, so nothing is found.
- **What does `purchase-count` do with `offset` or `limit`?** Decided: it ignores them, valid or
  not, like any field a command does not know.
