# 0011 How the code is laid out

`src/core` holds the model and the logic. `src/storage` holds the storage interface, its Postgres
and in-memory forms, and the migrations. `src/readers` holds one receipt reader per layout, and what
stands for a reader's service being up or down.
`src/cli` holds the command line, its JSON shapes, and the real clock, id source and file access
(reading and writing). The core imports only the storage interface from outside itself.

`bin/engine` runs the TypeScript directly through `tsx`; there is no build step.
