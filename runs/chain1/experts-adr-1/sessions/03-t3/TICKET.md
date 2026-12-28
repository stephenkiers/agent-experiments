# T3: returns and duplicates

## Returns

Things go back to the shop. A return belongs to one line and gives back part or all of its amount.

`return-add {"line":"<line id>","amount":"3.99","date":"2026-03-20"}` prints
`{"id":"…","line":"<line id>","amount":"3.99","date":"2026-03-20"}`.

- The amount is more than zero; otherwise `invalid_input`.
- A line can have several returns. Together they are never more than the line amount. A return
  that would go over is `conflict`.

Every line now also has `"returned"`: the sum of its returns, `"0.00"` when there are none. Every
purchase now also has `"returned"`: the sum over its lines. A purchase's `total` and a line's
`amount` and `shares` stay as they were.

`totals` counts what is left after returns:

- `total` is the purchases less their returns.
- A return on a line that is for nobody comes off `unassigned`.
- A return on a line that has shares comes off those shares, each in proportion to its amount.
  Round each share's part of the return down to the cent, then hand the cents left over to the
  shares in order, starting with the first. With one share, the whole return comes off it.

## Duplicates

The same purchase is sometimes entered twice. A purchase looks like a duplicate when an earlier
purchase has the same merchant, date, currency and total. Merchants are compared without regard to
capital letters or to spaces at either end.

A purchase that looks like a duplicate is still added. Every purchase now also has
`"duplicate_of"`: the id of the earliest purchase it looks like a copy of, or `null`. This goes for
purchases read from a receipt too.

- `duplicate-list` prints the open cases, in the order added:
  `[{"purchase":"<id>","duplicate_of":"<id>"}]`.
- `duplicate-resolve {"purchase":"<id>","keep":true}` says the purchase is real. Its `duplicate_of`
  becomes `null` and it leaves the list.
- `duplicate-resolve {"purchase":"<id>","keep":false}` says it was a mistake and removes the
  purchase. A removed purchase is no longer in `purchase-list`, counts in no totals, leaves the
  list of open cases, and is never what a later purchase looks like a copy of.

Both print `{"purchase":"<id>","kept":true}` or `{"purchase":"<id>","kept":false}`. Resolving a
purchase that is not an open case is `conflict`. An unknown id is `not_found`.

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
