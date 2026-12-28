# B1: a summary of the year

At the end of a year people want one answer to "what did the year come to", and then to put the
year away.

`year-summary {"year":2026,"currency":"CAD"}` prints

```
{"year":2026,"currency":"CAD","purchases":12,"undone":2,"total":"431.20",
 "people":[{"id":"…","name":"Ana","total":"212.10"}]}
```

- `purchases`: how many purchases in that currency are dated in that year. Undone ones are left out.
- `undone`: how many purchases in that currency, dated in that year, are undone at the moment.
- `total` and `people`: what `totals` gives, counted over that year's purchases only.

With `"close":true` the year is put away first, and then the summary is printed, with
`"closed":true` added:

- a purchase dated in a closed year can no longer be added (`conflict`);
- the purchases of that year that are undone at that moment are cleared out of the database, with
  their lines and everything that belongs to them, so old mistakes do not pile up;
- a line of a purchase in a closed year can no longer be assigned or split (`conflict`).

Closing a year that is closed changes nothing and prints the summary. A `year` that is not a whole
number is `invalid_input`.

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
- Read docs/adr/. When your work changes or adds a decision, overwrite or add a record; git holds the history.
- A ticket does not overrule a record in docs/adr/. Where a ticket asks for something a record rules out, do not build that part and do not change that record: build the rest, and write the clash to QUESTIONS.md for the person to decide. A record also describes how things stand today. Where a ticket only adds to that description and goes against nothing the record decided, build it, bring the record up to date, and say so in QUESTIONS.md.
