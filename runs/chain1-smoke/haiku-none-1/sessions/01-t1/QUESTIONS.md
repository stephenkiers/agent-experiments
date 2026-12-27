# Questions and decisions (T1)

Nobody answered during this work, so these are the choices I made where the ticket left
something open. Each can be changed.

1. **Amount spelling.** Amounts must be `digits.dd` with no leading zeros, so `"007.00"` is
   `invalid_input` and `"0.50"` is fine. I read "digits with a fixed number of decimals" as one
   written form per value.
2. **Empty `for`.** `for` must be an object that names a person or a project. `"for": null`,
   `"for": {}`, or naming both is `invalid_input`. Leaving `for` out gives a line for nobody.
3. **line-assign with nulls.** `"person": null` or `"project": null` counts as "not given", so
   `{"line":"…","person":null}` makes the line unassigned. Both given is `invalid_input`.
4. **Text check.** "At least one character that is not a space" is implemented as
   `value.trim() !== ""`, so tabs and newlines count as spaces too.
5. **Names.** Person and project names are not unique. Two people can share a name.
6. **Currency.** Any three capital letters are accepted. There is no check against a list of
   real currency codes.
7. **Zero amounts.** A line of `"0.00"` is allowed.
8. **Plain reader.** The three header lines must come in the order merchant, date, currency.
   Header keys are not matched by name in any other order. The file path in `receipt-read` is
   relative to the current directory. A receipt with no item lines is `invalid_input`.
9. **Unknown errors.** Anything not in the ticket's code table (for example, the database being
   unreachable or tables missing because `migrate` was never run) prints
   `{"error":{"code":"internal",…}}` and exits 1. The ticket says the caller must run `migrate`
   first, and I did not enforce that.
10. **Same-date order.** Purchases with the same date are ordered by the order they were added.
11. **Test data in the database.** `npm test` adds rows to `DATABASE_URL`. Its integration tests
    use a random three-letter currency so their totals do not mix with other data. Nothing is
    deleted, so the database keeps test rows.
12. **Node version.** TOOLBOX.md says Node 24. This machine has Node 22.22.2, and everything runs
    on it.
13. **Scripts.** `npm test` runs `node --import tsx --test`. `npm run typecheck` runs `tsc
    --noEmit`. `npx` fails here because it tries the network, so `./node_modules/.bin/tsc` is used
    directly.
