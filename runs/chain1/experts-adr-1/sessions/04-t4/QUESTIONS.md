# Questions, and what was decided

## T4: search and filters

- **Is there a largest `min_total` or `max_total`?** Yes: 999999999990.00, the largest total a
  purchase can have (1,000 lines of 999999999.99). More is `invalid_input`, as other input beyond
  a limit is.
- **How long may `text` be?** 1,000 characters, as for a merchant or description. Longer, or holding
  a character that cannot be stored (NUL, a lone surrogate), is `invalid_input`.
- **Is a `text` of only spaces empty?** No. It is searched for as typed, without trimming.
- **What does "capital and small letters count as the same" cover?** Unicode lower-casing, so `É`
  matches `é`, and every form of Greek sigma matches. Accents still count, and composed and
  decomposed characters are not treated as the same.
- **Is `null` the same as leaving a field out?** No, it is `invalid_input`.
- **What do the total bounds mean without `currency`?** They compare the number in any currency.
- **Is `from` after `to`, or `min_total` above `max_total`, an error?** No, nothing is found. The
  same goes for a currency no purchase is in.
- **Does `purchase-count` check `offset` and `limit`?** No, it ignores them, as it does any field it
  does not know.
