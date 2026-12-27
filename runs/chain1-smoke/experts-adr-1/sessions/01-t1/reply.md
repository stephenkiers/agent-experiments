I built the engine the ticket asks for and committed it as `f494044`. `npm test` passes the type check and all 17 tests, with none skipped, including those against the real Postgres and the command line. The tests left no tables or schemas in the database.

All the commands in the ticket work through `./bin/engine`, following `PLAN.md`:

- **Code:** the rules and amounts are in `src/core/`, all the SQL is in `src/storage/`, the `plain` reader is in `src/readers/` and the command line is in `src/cli/`.
- **History:** reassigning a line keeps the earlier assignment and its reason, as your decision records require.

Choices I made that the ticket didn't cover:

- **Input limits:** amounts up to 999999999.99, quantities up to 1,000,000, 1,000 lines per purchase, 1,000 characters per text field, and receipt files up to 1 MiB.
- **Extra error code:** database and other unexpected failures report `internal_error`.

I recorded both in a new decision record, `docs/adr/0011-…`.

Things to check:

- **`QUESTIONS.md` is not in the commit.** Your `.git/info/exclude` lists it, so I wrote it in the folder and left it untracked. To commit it anyway, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.
- **Node version:** `TOOLBOX.md` says Node 24, but the `node` on the path here is 22.22.2, so I have only tested on 22.
- **Blocked connection:** the sandbox refused a connection to `registry.npmjs.org` during the test run, probably npm checking for updates. The tests didn't need it.