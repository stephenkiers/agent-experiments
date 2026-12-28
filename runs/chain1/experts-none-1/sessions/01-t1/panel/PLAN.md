# Plan: T1 engine

1. **Set up the project.** `package.json` with `"type": "module"`, `pg` and `tsx` as dependencies, and `"test": "node --import tsx --test \"test/**/*.test.ts\""` (don't use `npx tsx`). Add a strict `tsconfig.json` with `noEmit` and Node types; `npx tsc --noEmit` must pass.

2. **Write `bin/engine`** as an executable `sh` script with LF endings. It finds the repository from its own location and runs `node --import <root>/node_modules/tsx/dist/loader.mjs <root>/src/cli.ts "$@"`. Don't `cd`: receipt paths are relative to the caller.

3. **Write the pure modules.**
   - **Money:** `^\d{1,12}\.\d{2}$` to `BigInt` cents and back. Leading zeros and `0.00` are accepted.
   - **Validation:** `quantity` is at most 2147483647. Only an absent field takes its default. Dates are real calendar dates, year 0000 excluded, handled without local time. Strings must pass `trim() !== ""`, contain no NUL or unpaired surrogate, and are stored untrimmed.
   - **Targets:** one parser for `for` and `line-assign`. A supplied key must be a string, and both keys is `invalid_input`. `for`, if present, is an object with exactly one; `line-assign` with neither clears.
   - **Errors:** one typed class.

4. **Write `migrate`:** numbered migrations recorded in `schema_migrations`, applied in one transaction under an advisory lock. Don't schema-qualify names.
   - All ids come from **one shared sequence**, stored as `bigint` and printed as strings.
   - Lines have an explicit position.
   - Shares are separate rows with line id, amount and nullable person/project foreign keys; a check requires exactly one. No one-share-per-line constraint.
   - Amounts are `bigint` cents. Totals are derived, never stored.

5. **Write the dispatcher** in `cli.ts`, with commands in a `Map`.
   - Check the command first, then the argument (extra arguments are `invalid_input`).
   - Each command is one transaction; print only after commit.
   - Unexpected failures, including no database, return code `internal` with a fixed message. Stderr gets no connection string or receipt text.
   - Use a connection timeout, close the pool, and set `process.exitCode` rather than calling `process.exit`.

6. **Implement the commands**, sharing one purchase serializer.
   - Finish all `invalid_input` checks before existence checks. Any id string that doesn't match, including a wrong kind, is `not_found`.
   - `line-assign` locks the line (`FOR UPDATE`), then replaces its shares.
   - Reads use `REPEATABLE READ`. Sort purchases by `(date, id)` and load lines and shares in bulk.
   - `unassigned` is line amounts minus stored shares. Sum in SQL or `BigInt`.

7. **Add the reader:** a pure text-to-`purchase-add`-input function, registered as `plain`, using the same validation and insert.
   - Strip a BOM, accept CRLF, trim lines and header values, skip blank lines.
   - Require lowercase `merchant:`, `date:`, `currency:` once each, in order, then at least one item.
   - Split quantity at the first ` x ` and amount at the last ` = `. Quantity is digits, at least 1.
   - Any other line rejects the whole receipt.
   - Accept only regular files up to 1 MB, checked before reading, with valid UTF-8. Missing is `not_found`; other file problems are `invalid_input`.

8. **Test** the pure modules directly and the commands through `./bin/engine`. Include rollback, reassignment, reconciliation and a second `migrate` over data. Create a unique schema, select it through `options=-c search_path=…` in the child's `DATABASE_URL`, and drop only that schema.

## Easy to get wrong
- Tests touching `public`: it may hold real purchases.
- Multiplying `amount` by `quantity`.
- Letting `pg` turn a `DATE` into a JavaScript `Date`; select it as text.
- Dropping `0.00` shares, or printing the unused `person`/`project` key.
- Oversized or odd ids reaching Postgres and causing `internal` instead of `not_found`.
- Interpolating input into SQL.
