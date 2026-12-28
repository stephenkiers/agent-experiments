# Questions, and what was decided

Nobody was there to ask, so each was decided and the work went on.

1. **What code does an unexpected failure get, such as an unreachable database?** The contract has
   none for it. Added `internal_error`; the detail goes to standard error.
2. **Is `"007.00"` an amount?** The contract says "a string of digits with a fixed number of
   decimals", so it is accepted and printed back as `"7.00"`.
3. **Is `null` the same as leaving a field out?** No. `"for": null`, `"quantity": null` and
   `"person": null` are `invalid_input`, so a caller's missing value never unassigns a line.
4. **Is `2.0` a whole number?** It is accepted: once the JSON is parsed it cannot be told from `2`.
   Quantities above 9007199254740991 are refused, as they cannot be held exactly.
5. **What does `receipt-read` do with a path that exists but cannot be read as text** (a folder, a
   photo, bytes that are not UTF-8)? `invalid_input`.
6. **How strict is the `plain` layout?** The headers must come in the order shown. Space around a
   line, Windows line endings and a byte order mark are ignored.
7. **TOOLBOX.md says Node 24, but the Node here is 22.** Nothing used needs 24.
