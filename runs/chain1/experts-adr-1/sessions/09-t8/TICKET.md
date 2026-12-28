# T8: a second receipt reader, and what happens when a reader is down

## A second reader

Some shops print receipts in another layout. A second reader, called `columns`, reads files like
this:

```
Corner Market|2026-03-14|USD
Oat milk|2|7.98
Bread|1|3.50
TOTAL|11.48
```

The first line is merchant, date and currency. Then one line per item: description, quantity,
amount. The last line is `TOTAL` and the sum. Empty lines are skipped. Spaces around a `|` are not
part of the value. If the `TOTAL` is not the sum of the item amounts, or the text does not follow
this layout, the reader cannot make sense of it: `invalid_input`, and nothing is added.

`receipt-read {"file":"<path>","reader":"columns"}` uses the new reader. `"reader":"plain"`, or no
`reader` at all, uses the first one, as before. Any other reader name is `invalid_input`.

Whichever reader read it, the purchase is added in the same way and printed in the same shape, and
everything that happens to a typed-in purchase happens to it (rules, the check for duplicates).

Every purchase now also has `"reader"`: the name of the reader it came through, or `null` for a
purchase that was typed in.

## When a reader is down

A reader stands for a service that can be out of order. For trying this out, the environment
variable `READERS_DOWN` holds the names of the readers that are down, with commas between them,
for example `READERS_DOWN=columns` or `READERS_DOWN=plain,columns`. Not set or empty: all are up.

`reader-list` prints `[{"name":"plain","up":true},{"name":"columns","up":false}]`, in that order.

When `receipt-read` needs a reader that is down:

- It fails with the code `reader_unavailable`. No purchase is added. The engine does not try the
  other reader.
- The receipt is kept waiting. This is the one failed command that leaves something behind. The
  engine keeps the text of the file, so the file itself is not needed again.

`receipt-waiting` prints the receipts that are waiting, in the order added:
`[{"id":"…","file":"<path as given>","reader":"columns"}]`.

`receipt-retry` goes through the waiting receipts, in the order added. Each one whose reader is up
now is read and added as a purchase, and stops waiting. Each one whose reader is still down keeps
waiting. A waiting receipt whose text the reader cannot make sense of stops waiting and adds
nothing. It prints

```
{"added":["<purchase id>", …],"failed":["<receipt id>", …],"waiting":<how many still wait>}
```

with `added` in the order the receipts were added, and `failed` holding the receipts the reader
could not make sense of.

A file that does not exist is `not_found`, whether the reader is up or down.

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
