# T1 plan

1. **Toolchain** (root): set `"type": "module"`; add `tsconfig.json` (`strict`, `noEmit`, `nodenext`, `types: ["node"]`, `allowImportingTsExtensions`); set `npm test` to `tsc --noEmit && node --import tsx --test "test/**/*.test.ts"`. Make `bin/engine` executable, running `exec node --import tsx …`.

2. **Core** (`src/core/`, split by concern; imports no `pg`, reader or CLI):
   - One money module using `bigint` cents. Leading zeros are accepted and normalised.
   - Limits: amount 999999999.99, quantity 1,000,000, 1,000 lines, 1,000 characters per text field.
   - Validate everything here. Require exact types and real dates (no year 0000). Reject blank (`trim() === ""`), NUL and unpaired surrogates. Store text as given.
   - Pass in storage, clock, id source (random UUIDs) and receipt reader.
   - Compute shares and totals from active records; store no sums.

3. **Storage** (`src/storage/`, all SQL, parameterised): one domain interface with "run atomically", implemented in memory (with rollback) and in Postgres.
   - Each line has assignment decisions (source `"person"`, reason, time, replaced time and reason). Shares belong to a decision and hold cents, currency and exactly one target. Store currency beside line amounts too.
   - `for` creates a decision. Every `line-assign`, including "nobody", replaces the current one and never deletes it.
   - Lock the line (`FOR UPDATE`) before replacing. Enforce zero-or-one share in core, with **no unique index**, so later splitting fits.
   - Order by identity columns and line position. Read totals and lists in one `REPEATABLE READ` snapshot, with a fixed number of queries. Select dates as text.

4. **Migrations:** numbered `.sql` files located relative to the source. Under an advisory lock, apply each pending file and its record in one transaction.

5. **Reader** (`src/readers/`): `read(text) -> draft`, registered as `plain`.
   - Require lowercase headers in the shown order, then at least one item. Trim lines and values; skip blank lines.
   - Take quantity before the first ` x `, amount after the last ` = `.
   - Errors give line number and rule, never file text.
   - Receipt import uses the same validation and add function as `purchase-add`.

6. **CLI** (`src/cli/`): a command table, wiring and explicit output shaping.
   - Resolve paths from the working directory. Read only regular files (open non-blocking, check the handle), up to 1 MiB, valid UTF-8, BOM allowed. Otherwise `invalid_input`.
   - Check the command name first (`__proto__` is unknown). No command is `unknown_command`; extra or empty arguments are `invalid_input`.
   - Add `internal_error` with a fixed message; for an unmigrated database, say to run `migrate`. Stderr gets only a category and error code. Set a connection timeout.
   - Set `process.exitCode`, don't call `process.exit()`, and close the pool.

7. **Tests** (`test/`): run storage contract tests against both implementations; in-memory always, Postgres and CLI only with `DATABASE_URL` (otherwise visibly skipped).
   - Each run creates, uses (`search_path`) and drops only its own random schema, through a helper inside `src/storage/`. Never name `public.`.
   - Use stand-in clock, ids and readers, including a failing reader that leaves nothing stored.
   - Cover rollback, reassignment, totals and each grammar rule. Confirm the test count is non-zero.

8. **README:** state that there is no authentication; anyone with `DATABASE_URL` can read and change everything.

## Easy to get wrong

- `for: {}`, both targets, or `null` anywhere in them is `invalid_input`; it must never unassign.
- Any unknown or wrong-kind id **string** is `not_found`, never a database cast error. Non-strings are `invalid_input`.
- Validate format before existence, and everything before writing.
- Convert `pg` bigint strings to `BigInt`, never `Number`.
- Line amounts are never multiplied by quantity.
- No splitting, history, edit or deduplication features.
