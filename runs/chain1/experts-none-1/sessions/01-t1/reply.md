I built the T1 engine as TICKET.md describes and committed it as `e077456`. All 13 tests pass under `npm test`, and `npx tsc --noEmit` reports no errors.

**What's in place:**
- `./bin/engine` handles all the commands: `migrate`, people and projects, purchases, `line-assign`, `totals` and `receipt-read` with the `plain` reader.
- I followed PLAN.md. The command logic is in `src/`, with `src/store.ts` holding the database queries.
- The tests cover the pure logic directly and the commands through `./bin/engine`. They run in a temporary database schema that is removed afterwards, so they don't touch your data.

**Worth knowing:**
- **`QUESTIONS.md` is not in the commit.** Your `.git/info/exclude` ignores it, along with `TICKET.md` and `PLAN.md`, so I left it in the folder. If you want it tracked, run `git add -f QUESTIONS.md`.
- **Node version:** `TOOLBOX.md` says Node 24, but the shell here has 22.22, so the code is only tested on 22.
- **Extra error code:** unexpected failures, such as an unreachable database, return `internal`, which isn't in the ticket's table of codes.
- **Limits I chose:** amounts can have up to 12 digits before the decimal point, and receipt files can be up to 1 MB.

`QUESTIONS.md` lists these and the other points the ticket left open, with what I decided for each.