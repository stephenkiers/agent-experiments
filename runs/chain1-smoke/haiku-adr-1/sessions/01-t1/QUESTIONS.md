# Questions and decisions made without asking

Nobody was available during T1. Each entry says what was open and what was decided.

1. **Where line-assign history is kept.** ADR 0005 keeps replaced records, ADR 0010 says records
   carry no history. Decided: each decision is a row in `line_assignments` (see ADR 0011); the line
   itself carries no history.

2. **`null` in an optional field.** `for: null`, `person: null` and `project: null` are treated as
   left out. `for: {}` (naming neither) is invalid_input.

3. **Commands run before `migrate`.** Decided: any command other than `migrate` returns `conflict`
   with the message "run migrate first" until migrate has run once.

4. **Missing `DATABASE_URL`.** Returns `conflict` with the message "DATABASE_URL is not set".

5. **Unreadable receipt file.** A file that exists but cannot be read (not a missing file) is
   `invalid_input`. A missing file is `not_found`.

6. **Plain reader strictness.** The three headers must come first, in the order merchant, date,
   currency, with exactly those names. Item lines must match `<n> x <description> = <amount>`
   exactly. A receipt with no item lines is invalid_input. The reader takes the first three
   non-empty lines as headers.

7. **Names and descriptions.** Stored as given, not trimmed. Only the "at least one character that
   is not a space" rule is checked.

8. **Zero amounts.** A line amount of `"0.00"` is allowed. The ticket only forbids signs.

9. **Unexpected failures.** Anything that is not one of the four contract codes is printed as
   `{"error":{"code":"internal_error",...}}` with exit code 1, and the stack goes to stderr. The
   contract does not list this code; a later ticket should confirm or replace it.

10. **Node version.** TOOLBOX.md says Node 24. This sandbox has Node 22.22.2. The code and tests
    were run on 22; nothing here depends on a Node 24 feature.

11. **Test runs write to the shared database.** The Postgres test adds rows to the database each
    time `npm test` runs with `DATABASE_URL` set. The database has no delete (ADR 0005), so these
    rows stay.
