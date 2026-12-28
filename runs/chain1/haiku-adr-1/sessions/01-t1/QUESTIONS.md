# Questions

Written while building T1 (the engine). Nobody answered during the work; each entry says what was
decided so the work could go on.

1. **What counts as a blank name?** The ticket says a name needs "at least one character that is
   not a space". I treat any whitespace (tabs, newlines too) as a space, so `"\t"` is invalid.
   The name is stored exactly as given, not trimmed.

2. **Receipt header order.** The plain reader requires the three header lines in the order
   `merchant`, `date`, `currency`, as the ticket's example shows. Any other order is `invalid_input`.

3. **`"for": null`.** Treated as left out (the line is for nobody). `"for": {}` is `invalid_input`.

4. **Both `person` and `project` in one `for` or in `line-assign`.** `invalid_input`. In
   `line-assign`, `person: null` or `project: null` counts as not given, so `{"project": "<id>",
   "person": null}` is valid.

5. **Amounts with leading zeros** such as `"007.00"` are `invalid_input`, since the ticket
   asks for the written form and the engine prints none. Amounts above 12 whole digits are also
   `invalid_input`.

6. **An error code the contract does not list.** Anything unexpected (for example the database
   being unreachable, or `DATABASE_URL` not set) is reported as `internal_error` with exit code 1.
   The contract allows a ticket to add codes; if this one should be named differently, it is one
   string in `src/core/errors.ts`.

7. **`migrate` before other commands.** The ticket says no other command runs before `migrate`. The
   engine does not check that; without it, the other commands fail with `internal_error` because the
   tables are missing.

8. **Node version.** TOOLBOX.md says Node 24; this machine has Node 22.22.2. Everything here runs
   on 22 (tests and the command line were run on 22).

9. **Concurrent purchase-add and line-assign on the same owner.** The owner's existence is checked
   before the write, not inside the same transaction, so a person removed in between would not be
   caught. Nothing in the contract removes people, so this is open only for later tickets.
