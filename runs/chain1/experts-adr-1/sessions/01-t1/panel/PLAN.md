# T1 plan

1. **Set up the project** (root): `"type": "module"`, strict `tsconfig.json` with `noEmit`, and `npm test` running `tsc --noEmit`, then `node --import tsx --test <explicit glob>`. Install nothing. `bin/engine` is an executable, extensionless Node script that loads `tsx` and the CLI relative to itself, without changing directory.

2. **Write the core** (`src/core`, importing no readers or CLI):
   - Money in one module, as `bigint` cents.
   - Targets as `{kind, id}`, with shares always a list.
   - One typed error carrying a code.
   - One validator and write path for purchases.
   - Inject storage, clock, ID source (random UUIDs) and reader registry.

3. **Set these limits:** amount ≤ `999999999.99`; quantity ≤ 1,000,000; 1–1,000 lines; strings ≤ 1,000 characters; receipts ≤ 1,048,576 bytes. Accept leading zeros and zero amounts. Reject NUL, lone surrogates, impossible dates and year 0000. Keep text as typed.

4. **Add storage** (`src/storage`): one interface with a unit of work, implemented for Postgres and in memory (with rollback). All SQL stays here, parameterized.

5. **Add migrations:** numbered SQL files, located relative to the source, applied and recorded in one transaction under an advisory lock.
   - IDs are `text`; order uses sequences or line positions.
   - Shares have their own table: cents, two nullable foreign keys (exactly one set), retired time and reason.
   - Assignment decisions have another: line, chosen by a person, time.

6. **Implement assignment.** `for` records a share and decision. `line-assign` locks the line, retires the old share, adds any new one and records the decision. It changes nothing only if both the target and an existing decision already match. Unassigning a never-decided line still records a decision. Add no one-active-share unique index, so later splits remain possible; the line lock enforces today's rule.

7. **Implement reads.** Calculate totals from lines and active shares. Each read uses one repeatable-read snapshot.

8. **Add the `plain` reader** (`src/readers`): a pure text-to-draft function.
   - Require headers in ticket order and at least one item.
   - Allow BOM, CRLF, surrounding whitespace and blank lines.
   - Split items at the first ` x ` and last ` = `.
   - Reject any unrecognised line.

9. **Read receipt files** in the command layer. Resolve against the caller's directory, open nonblocking, check the handle is a regular file within the size limit, and decode UTF-8 fatally. Missing is `not_found`; other file failures are `invalid_input`.

10. **Build the CLI** (`src/cli`): a `Map` of commands and one error handler. Check command, then argument count and input format, then IDs. Unexpected failures, including absent or unmigrated database, return `internal_error` with a fixed message. Set a connection timeout, close the pool and use `process.exitCode`.

11. **Test.**
    - Logic in memory, including a stand-in reader.
    - Shared storage tests on both implementations.
    - End-to-end tests of every command and error, one launched from another directory.
    - Concurrent assignment.
    - Postgres tests use a unique schema per file, set through URL `options=-c search_path=…`, and drop only that schema. Fail clearly without `DATABASE_URL`.

12. **Write a README:** limits, `internal_error`, receipt format, running tests.

## Easy to get wrong

- A present `for` must be an object with exactly one of `person` or `project`, as a string. `null` is invalid, never "unassign".
- Unknown or wrong-kind IDs are `not_found`, without database cast errors.
- Error messages and stderr must not expose receipt contents or the connection string. Don't store receipt text or paths.
- Convert Postgres `bigint` and sums directly to `BigInt`; select dates as formatted text.
- A bad final line must leave nothing behind.
- Don't deduplicate, retry writes or multiply amount by quantity.
- Migration SQL must not name `public` or reset data.
