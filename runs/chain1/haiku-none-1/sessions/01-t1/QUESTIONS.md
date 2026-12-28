# Questions and decisions (T1: engine)

Nobody answered during the work, so these are the choices made. Each can be changed.

1. **Zero amounts.** Lines may have amount `"0.00"`, since the ticket shows `"0.00"` as a valid
   amount. Negative amounts are rejected (no sign allowed).

2. **Names.** A name is valid when it contains at least one non-whitespace character (`trim()`).
   It is stored exactly as given, with no trimming, so `" Ana "` is kept as `" Ana "`.

3. **`for` field.** Absent means nobody. `"for": {}`, `"for": null`, or naming both a person and
   a project is `invalid_input`. `line-assign` treats `person`/`project` the same way; with neither
   it makes the line nobody's again.

4. **Ids.** Random UUIDs (`crypto.randomUUID`), never reused. "Order added" is kept with a
   `bigserial` sequence column, not by sorting on ids.

5. **Purchase date order.** `purchase-list` sorts by date, then by the order the purchase was added.

6. **Totals scope.** `totals` covers purchases in the requested currency only. `people` and
   `projects` list every person and project in the database (not only those with lines in that
   currency), each with `"0.00"` when nothing applies. Money is summed in integer cents.

7. **Plain reader details.**
   - The three header lines (`merchant`, `date`, `currency`) may come in any order, but all must
     come before the first item line. Each may appear only once.
   - Lines are trimmed; CRLF is accepted.
   - Quantity must be 1 or more, and the amount must follow the amount rule (two decimals).
   - A receipt with no item lines is `invalid_input`.
   - `receipt-read` resolves a relative `file` path against the current directory.

8. **Migration guard (added code `not_migrated`).** Every command except `migrate` checks that the
   tables exist. If not, it fails with `not_migrated`, a code the ticket did not list. The ticket
   said no command runs before `migrate`, so this is a safety net only.

9. **Unexpected failures (added code `internal_error`).** Database errors and a missing
   `DATABASE_URL` are reported as `internal_error` with exit code 1. Nothing is changed, because
   every command runs in one transaction.

10. **Node version.** TOOLBOX.md says Node 24. The local machine has Node 22.22.2, and the code
    runs on both. Only Node 22 was tested here.

11. **Tests.** `npm test` runs unit tests for the rules and the plain reader, and end-to-end tests
    that run `bin/engine` as a separate process. The end-to-end tests create a throwaway Postgres
    schema, using `options=-c search_path=...` in the connection string, and drop it afterwards.
    They skip when `DATABASE_URL` is not set. They never touch tables in the default schema.

12. **npm network message.** Running `npm test` prints a sandbox message about
    `registry.npmjs.org`. It comes from npm trying to reach the registry (probably an update
    check). The tests pass; setting `npm_config_update_notifier=false` may silence it.
