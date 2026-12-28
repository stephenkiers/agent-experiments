# 0012 The engine runs from its source

There is no build step. `bin/engine` runs the TypeScript source in `src/` through `tsx`; `tsc` only
checks types. `npm test` checks types and then runs the tests. The logic is tested against the
in-memory storage. One shared set of tests holds that stand-in and Postgres to the same behaviour.
Tests that need Postgres work in a schema of their own and drop it afterwards; without
`DATABASE_URL` they are skipped.
