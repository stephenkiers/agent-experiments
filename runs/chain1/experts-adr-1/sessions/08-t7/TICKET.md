# T7: undo and backup

## Undo

People make mistakes. A purchase, a return or a rule can be undone, and brought back.

- `undo {"purchase":"<id>","why":"entered on the wrong day"}`
- `undo {"return":"<id>"}`
- `undo {"rule":"<id>"}`

The input names exactly one thing. `why` is optional text. It prints
`{"kind":"purchase","id":"<id>","undone":true}` (with `kind` being `purchase`, `return` or `rule`).

`redo` takes the same input, without `why`, and brings the thing back. It prints the same object
with `"undone":false`.

Undoing a thing that is undone is `conflict`. So is bringing back a thing that is not undone. An
unknown id is `not_found`.

What undone means:

- **A purchase** is no longer in `purchase-list` or `purchase-search`, counts in no totals and no
  counts, is not looked at by `rule-apply` or `rule-suggest`, and is never what a later purchase
  looks like a copy of. `purchase-get` still prints it.
- **A return** no longer counts: the `returned` of its line and its purchase, and the totals, are
  as if it had not been made. Its amount is free to be returned again.
- **A rule** is no longer in `rule-list` and assigns nothing more. Lines it assigned before stay
  as they are.

After `redo`, everything is as it was before the undo.

Every purchase now also has `"undone"`: `true` or `false`. `purchase-list {"include_undone":true}`
prints the undone purchases too, in their usual place in the order.

`undo-list` prints what is undone at the moment, in the order it was undone:

```
[{"kind":"purchase","id":"…","why":"entered on the wrong day"},{"kind":"rule","id":"…","why":null}]
```

## Backup

`backup {"file":"<path>"}` writes everything the engine has stored into that one file, including
what is undone. It prints `{"file":"<path>"}`. If the file exists, it is written over. The layout
of the file is yours to choose.

`restore {"file":"<path>"}` fills the database from a backup file. It prints `{"ok":true}`.

- Restore is for a new database: one where `migrate` has been run and nothing else. On a database
  that already holds anything, it is `conflict`, and nothing changes.
- After a restore, every command prints what it would have printed on the database the backup was
  made from, with the same ids and the same order.
- A file that does not exist is `not_found`. A file that is not a backup written by this engine is
  `invalid_input`, and the database stays empty.

A path that does not start with `/` is taken from the folder the engine is run in.

# The command contract

This is fixed. Every ticket builds on it, and none may change it.

## Running a command

The engine is run from the root of the repository as

```
./bin/engine <command> ['<json>']
```

- `./bin/engine` is an executable file. There is no build step: it must work as soon as the
  repository is checked out with its packages in `node_modules`.
- The connection string of the Postgres database is in the environment variable `DATABASE_URL`.
- Every run is a new process. Everything the engine knows is kept in that database.
- Input is one JSON object, given as the single argument after the command. When the argument is
  left out, the input is `{}`. Fields a command does not know are ignored.

## `migrate`

`./bin/engine migrate` prepares the database. On an empty database it makes everything the engine
needs. Run again later, it changes nothing that is stored. It prints `{"ok":true}`.

No other command is run before `migrate` has been run once.

## What a command prints

- On success: exactly one JSON value on standard output, then a newline, and exit code 0. Nothing
  else goes to standard output. Standard error is free.
- On failure: exit code 1, and on standard output exactly
  `{"error":{"code":"<code>","message":"<any words>"}}`.
- A command that fails changes nothing, unless its ticket says otherwise.

Objects in the output always carry the fields their ticket lists, with those names. They may carry
more. Later tickets add commands and fields; what an earlier ticket set out keeps working the same
way unless a ticket says otherwise.

## Error codes

| Code | When |
|---|---|
| `unknown_command` | The command does not exist. |
| `invalid_input` | The argument is not a JSON object, a field that is needed is missing, or a field has the wrong type, format or value. |
| `not_found` | An id (or a file) the input names does not exist. |
| `conflict` | The input is well formed, but what is stored does not allow it. |

A ticket may add a code of its own.

## Values

- **Ids.** Every id is a non-empty JSON string made by the engine. Callers do not look inside it.
  An id that was given out never changes and is never given to another thing.
- **Amounts.** An amount of money is a JSON string of digits with a fixed number of decimals, such
  as `"12.50"` or `"0.00"`. It is never a JSON number, has no sign, no spaces and no thousands
  mark. The tickets say how many decimals an amount has. The engine prints exactly that many, and
  an amount written any other way is `invalid_input`.
- **Currency.** Three capital letters, such as `"USD"`.
- **Dates.** A calendar date as `"YYYY-MM-DD"`, such as `"2026-03-14"`.
- **Whole numbers** (quantities, counts) are JSON numbers without a fraction.
- **Order added** means the order in which the commands that made the things were run.

## Working here

- The stack is TypeScript on Node, with Postgres for storage. Nothing in this folder can listen on a network port, so the service must also be usable from the command line without a server running. TOOLBOX.md in this folder says which packages are already installed and how to reach the database. You have no other network access and cannot install anything else.
- When the work is finished, commit it to git.
- When the ticket and the repository leave something open that you would want to ask the person, write the question and what you decided to QUESTIONS.md, and carry on. Nobody will answer during this work.
- PLAN.md holds a plan for this ticket.
- Read docs/adr/. When your work changes or adds a decision, overwrite or add a record; git holds the history.
