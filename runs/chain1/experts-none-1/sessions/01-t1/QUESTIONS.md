# Questions and decisions

The ticket leaves these open. Each has what was decided.

## T1

1. **How large can an amount be?** Up to 12 digits before the decimals (`999999999999.99`); longer is
   `invalid_input`. Leading zeros (`"007.10"`) and `"0.00"` are accepted.
2. **How large can a quantity be?** Up to 2147483647. `2.0` in JSON counts as the whole number 2.
3. **What if something unexpected fails, such as the database being unreachable?** The table of codes
   has nothing for this, so the code is `internal`, with a fixed message.
4. **Which dates are valid?** Real calendar dates from year 0001 to 9999.
5. **Which strings are refused besides blank ones?** Ones that cannot be stored unchanged (a NUL
   character or an unpaired surrogate). Accepted strings are stored as given, not trimmed. In
   receipts, lines and values are trimmed.
6. **Is `"for": {}` or `"for": null` allowed?** No, `invalid_input`. Leave `for` out for nobody.
   Likewise `"person": null` in `line-assign`; leave both keys out to clear a line.
7. **What may a receipt file be?** A regular UTF-8 file of at most 1 MB; anything else that exists is
   `invalid_input`. A byte-order mark and CRLF line ends are accepted.
8. **How strict is the `plain` layout?** The three headers must be lowercase and in the order shown.
   Any line after them that is not an item (a printed total, say) rejects the whole receipt.
9. **Which Node version?** TOOLBOX.md says 24, but the shell this was built in has 22.22. The code
   was tested on 22 only.
