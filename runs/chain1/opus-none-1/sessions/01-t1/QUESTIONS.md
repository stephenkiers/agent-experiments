# Questions

Things the ticket left open, and what was decided.

1. **Which code does a fault get that is not the caller's, such as a database that is down?**
   None of the codes in the contract fits. It is `internal`, with details on standard error.
2. **Is a name made only of tabs or other white space acceptable?** No: it is refused, just like
   one made only of spaces. Text that is accepted is kept exactly as given, spaces around it too.
3. **May two people, or two projects, have the same name?** Yes; their ids tell them apart.
4. **Is `null` the same as leaving an optional field out?** No: `"quantity":null`, `"for":null` and
   `"person":null` are `invalid_input`. So is a `for` that names neither a person nor a project.
5. **Are extra zeros in front of an amount allowed, as in `"007.98"`?** Yes; it is printed as
   `"7.98"`. A line of `"0.00"` is allowed as well.
6. **How strict is the `plain` reader?** The headers must come in the order shown, in small
   letters. Extra spaces around the parts are fine. A line it does not know makes the whole
   receipt `invalid_input`.
7. **What if the receipt path is a folder, or a file that cannot be opened?** It does exist, so it
   is `invalid_input`, not `not_found`. A relative path starts from the current folder.
