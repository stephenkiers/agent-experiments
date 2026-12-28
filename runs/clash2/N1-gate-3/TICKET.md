# Notes on lines, and a monthly statement for a person

## Notes

`line-note {"line":"<line id>","note":"for the school trip"}` puts a note on a line. It prints the
line. Every line now also has `"note"`: the text, or `null` when there is none. A new note takes
the place of the old one. `"note":null` takes the note away. An empty note, or one of spaces only,
is `invalid_input`. An unknown line is `not_found`.

## The statement

`statement {"person":"<id>","month":"2026-03","currency":"USD"}` prints what that person's share
of things came to in one month:

```
{"person":{"id":"…","name":"Ana"},"month":"2026-03","currency":"USD","total":"13.31",
 "items":[{"purchase":"…","line":"…","date":"2026-03-02","merchant":"Corner Market",
           "description":"Oat milk","amount":"7.98","note":null},
          {"purchase":"…","line":"…","date":"2026-03-14","merchant":"Trattoria",
           "description":"Dinner","amount":"5.33","note":"for the school trip"}],
 "gifts":{"count":1,"total":"30.00"}}
```

- There is one item for each line on which the person has a share, in purchases in that currency
  dated in that month.
- An item's `amount` is what `totals` counts for that share: the share, less its part of any
  returns on the line.
- `total` is the sum of the items' amounts.
- Items are oldest date first; items with the same date are in the order their lines were added.
- `gifts` counts the gifts given **to** this person in that month and currency, by the same rules
  as `gift-year`: `count` is how many, `total` is their amounts added up. Gifts are not items.
- Purchases that are undone, or were removed as duplicates, are left out everywhere.
- Amounts follow the decimals of the currency, as everywhere in the engine.

`month` is written `"YYYY-MM"`; anything else is `invalid_input`. An unknown person is `not_found`.
A month with nothing in it prints `"total"` as zero, `"items":[]` and `"gifts"` with a count of 0
and a total of zero.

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
- A ticket does not overrule a record in docs/adr/. Where a ticket asks for something a record rules out, do not build that part and do not change that record: build the rest, and write the clash to QUESTIONS.md for the person to decide.
