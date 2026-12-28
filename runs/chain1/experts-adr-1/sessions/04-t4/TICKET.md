# T4: search and filters

`purchase-search` finds purchases. It prints an array of purchases, in the same shape and the same
order as `purchase-list`.

```
purchase-search {"text":"milk","from":"2026-03-01","to":"2026-03-31","person":"<id>"}
```

Every field is optional. A purchase is found when it passes every filter that is given. With no
filter, every purchase is found.

| Field | A purchase passes when |
|---|---|
| `text` | its merchant, or the description of at least one of its lines, contains the text. Capital and small letters count as the same. The text is taken as plain characters: `%` means a percent sign and `_` an underscore. |
| `from` | its date is that date or later. |
| `to` | its date is that date or earlier. |
| `person` | at least one of its lines has a share for that person. An unknown id is `not_found`. |
| `project` | at least one of its lines has a share for that project. An unknown id is `not_found`. |
| `unassigned` | `true`: at least one of its lines is for nobody. `false`: none of its lines is for nobody. |
| `min_total` | its total is that amount or more. |
| `max_total` | its total is that amount or less. |
| `currency` | it is in that currency. |

A date or an amount that is not written the way the contract says is `invalid_input`. So is a
`text` that is empty.

## Part of the result

Two more optional fields cut the result down after the filters:

- `offset`: a whole number, 0 or more. Skip that many purchases from the start.
- `limit`: a whole number, 1 or more. Print at most that many.

With both, skip first, then cut. `{"offset":1,"limit":2}` prints the second and third purchase
found.

## Counting

`purchase-count` takes the same filters (not `offset` or `limit`) and prints how many purchases
pass and the sum of their `total`, per currency, with the currencies in A to Z order:

```
{"count":3,"totals":[{"currency":"EUR","total":"12.00"},{"currency":"USD","total":"47.48"}]}
```

With nothing found it prints `{"count":0,"totals":[]}`.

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
