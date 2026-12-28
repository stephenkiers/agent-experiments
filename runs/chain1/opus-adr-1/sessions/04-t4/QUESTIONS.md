# Questions left open

## T4: search and filters

- **May `text` be only spaces?** The ticket refuses only an empty text. Decided: yes; the spaces
  are looked for as plain characters, and nothing is trimmed. A text with a character that could never
  be stored (NUL, half a surrogate pair) is `invalid_input`, as it is for names.
- **May `person` and `project` be given together?** `line-assign` refuses both, but here every filter
  stands alone. Decided: yes; the purchase needs a share for each, not necessarily in the same line.
- **What if `from` is after `to`, or `min_total` is above `max_total`?** Decided: that is not an
  error; no purchase passes, so nothing is found.
- **Do accents count?** The ticket only makes capital and small letters the same. Decided: `é` and
  `e` are different, while `É` and `é` are the same.
- **What does `purchase-count` do with `offset` and `limit`?** Decided: it ignores them, whatever
  their value, as the contract says for fields a command does not know.
