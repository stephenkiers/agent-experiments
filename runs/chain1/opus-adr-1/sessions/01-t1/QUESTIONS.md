# Questions, and what was decided meanwhile

1. **What should a failure that is not the caller's doing say (the database cannot be reached, a bug)?**
   The contract has no code for it. Decided: `internal_error`, with the details on standard error.
2. **Is a name made only of tabs or line breaks blank?** Decided: yes, every kind of white space
   counts as a space. Text that is accepted is kept as given, not trimmed.
3. **Text with a NUL character or half a surrogate pair?** Postgres cannot keep it unchanged.
   Decided: `invalid_input`. In an id it is `not_found`, as no such id was ever given out.
4. **Is `null` the same as leaving a field out?** Decided: no, it is a wrong type, `invalid_input`.
   So `line-assign` with `"person":null` is refused; leave the field out to unassign.
5. **May an amount be zero, or have leading zeros (`"007.98"`)?** The contract asks for digits with two
   decimals. Decided: both are accepted, and the engine prints `"7.98"`.
6. **When the input is wrong and also names an unknown id, which code?** Decided: `invalid_input`; the
   whole input is checked before anything is looked up.
7. **May the header lines of a `plain` receipt come in another order?** Decided: no; merchant, date,
   currency, as in the ticket. Extra spaces around the parts of a line are accepted.
8. **A receipt path that exists but cannot be read as text (a folder, a photo, no permission)?**
   Decided: `invalid_input`.
9. **How large may a quantity be?** Decided: up to 9007199254740991, the largest whole number JSON
   numbers hold exactly here. Amounts have no such limit.
