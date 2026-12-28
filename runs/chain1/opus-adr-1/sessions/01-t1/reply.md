The engine is built, and every command in the ticket works through `./bin/engine`. I committed it to `main`. `npm test` checks types and then runs 29 tests, all passing, including the real executable against your Postgres database.

- **Layout:** the logic is in `src/core`, all SQL is in `src/storage`, the `plain` reader is in `src/readers`, and the command line is in `src/cli`.
- **Database:** I haven't run `migrate` on your actual database, so it is still empty; run `./bin/engine migrate` first. The tests used temporary schemas and dropped them afterwards.
- **Reassigned lines:** the old assignment is marked as removed and kept, with when and why, as the decision records require.
- **Decision records:** I added two. 0011 says a command checks its whole input before looking anything up. 0012 says the engine runs from source with no build step.
- **Node version:** this machine runs Node 22.22.2, while `TOOLBOX.md` says 24. I tested only on 22.

`QUESTIONS.md` lists nine things the ticket left open and what I decided. These three are the most worth checking:

- **New error code:** failures that aren't the caller's fault, such as an unreachable database, return `internal_error`. The contract had no code for this.
- **`null` values:** `null` counts as a wrong type, not as a field left out. To unassign a line, omit `person` and `project`.
- **Receipt headers:** they must be in the ticket's order: merchant, date, currency.

`QUESTIONS.md` is not in the commit, because this repository's local git exclude list ignores it. The file is in the folder.