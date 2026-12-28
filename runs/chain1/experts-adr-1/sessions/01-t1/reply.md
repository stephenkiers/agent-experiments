The engine from `TICKET.md` is built and committed (`1415cb3`). `npm test` passes: the type check plus all 16 tests, run against both the in-memory store and the real Postgres database.

All the commands in the ticket are there and run through `./bin/engine` with no build step. I followed `PLAN.md`, added a README, and added two decision records (`docs/adr/0011` and `0012`). The tests work in temporary schemas and drop them afterwards, so run `./bin/engine migrate` before using the database for real.

**Choices that go beyond the ticket, so you may want to change them:**
- **Upper limits:** a line amount can be at most `999999999.99`, a quantity 1,000,000, a purchase 1,000 lines, and text 1,000 characters. Receipt files can be at most 1 MiB. The ticket sets no limits, so some input it would allow is rejected as `invalid_input`.
- **Extra error code:** `internal_error` covers failures that aren't the caller's fault, such as an unreachable or unmigrated database.
- **Strict receipts:** the `plain` reader rejects the whole receipt if any line isn't a header or an item, including a printed total.

These and the other open points are in `QUESTIONS.md`. That file isn't in the commit: the repository's `.git/info/exclude` lists it, along with `TICKET.md` and `PLAN.md`.