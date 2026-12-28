# T9: every currency has its own number of decimals

Until now every amount had two decimals, in every currency. That was wrong. The yen has no
decimals and the Kuwaiti dinar has three. From now on the currency decides.

| Currency | Decimals | An amount looks like |
|---|---|---|
| `JPY`, `KRW` | 0 | `"1200"` |
| `KWD`, `BHD` | 3 | `"1.250"` |
| every other currency | 2 | `"12.50"` |

This goes for every amount the engine reads and every amount it prints, in every command: line
amounts, totals, shares, splits by amount, returns, gifts, search, counts, receipts in both
layouts, backups, and anything else that holds money.

- An amount is written with exactly the decimals of its currency. `"1200.00"` in `JPY`, `"1.25"`
  in `KWD` and `"12.5"` or `"12.500"` in `USD` are `invalid_input`.
- An amount is printed with exactly the decimals of its currency. Zero is `"0"` in `JPY`, `"0.000"`
  in `KWD` and `"0.00"` in `USD`.
- Where the engine rounded down to the cent and handed out the cents left over, it now does the
  same with the smallest unit of the currency: 1 yen, or 0.001 dinar. `"100"` in `JPY` by `share`
  with values 1, 1, 1 gives `"34"`, `"33"`, `"33"`. `"1.000"` in `KWD` the same way gives
  `"0.334"`, `"0.333"`, `"0.333"`.
- Nothing changes for a currency with two decimals. Everything that worked for `USD` works exactly
  as it did.
- Amounts stored before this change keep their value.

`min_total` and `max_total` in `purchase-search` and `purchase-count` are not tied to one
currency. They are now accepted with 0, 2 or 3 decimals and compared as plain numbers: `"1000"`,
`"1000.00"` and `"1000.000"` mean the same.

One new command: `currency-info {"currency":"JPY"}` prints `{"currency":"JPY","decimals":0}`. It
answers for any code of three capital letters. Anything else is `invalid_input`.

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
