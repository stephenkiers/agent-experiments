# 0013 The command line runs from source with no build step

`./bin/engine` is a shell script that starts Node with the `tsx` loader from `node_modules` and runs
`src/cli/engine.ts`. The loader is named by its full path, because `node --import tsx` resolves
from the current directory and the engine must run from the repository root only. Every run is a
new process. Storage is Postgres, reached through `DATABASE_URL`; the in-memory stand-in is used
only by the tests.
