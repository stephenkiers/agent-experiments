# T1: set up the engine

Build an engine that records what each purchase contained and who or what each item was for, and
works out the amounts. The stack is TypeScript on Node, with Postgres for storage. It is used
through the command line set out in the command contract.

Write tests for the logic. `npm test` runs them and exits 0 when they pass.

## Amounts

Every amount has exactly two decimals, in every currency: `"7.98"`, `"0.50"`, `"120.00"`.

## People and projects

An item is for a person or for a project.

- `person-add {"name":"Ana"}` prints `{"id":"…","name":"Ana"}`.
- `person-list` prints an array of those objects, in the order added.
- `project-add {"name":"Kitchen"}` and `project-list` work the same way for projects.

A name is a string with at least one character that is not a space; otherwise `invalid_input`.

## Purchases

```
purchase-add {"merchant":"Corner Market","date":"2026-03-14","currency":"USD",
              "lines":[{"description":"Oat milk","quantity":2,"amount":"7.98","for":{"person":"<id>"}},
                       {"description":"Paint","amount":"24.00","for":{"project":"<id>"}},
                       {"description":"Bread","amount":"3.50"}]}
```

- `merchant` and `description` are strings with at least one character that is not a space.
- `lines` has at least one line. `quantity` is a whole number, 1 or more; left out, it is 1.
- `amount` is what the whole line cost, not the price of one.
- `for` is optional. It names one person or one project. An id that does not exist is `not_found`.

It prints the purchase:

```
{"id":"…","merchant":"Corner Market","date":"2026-03-14","currency":"USD","total":"35.48",
 "lines":[{"id":"…","description":"Oat milk","quantity":2,"amount":"7.98",
           "shares":[{"person":"<id>","amount":"7.98"}]},
          {"id":"…","description":"Paint","quantity":1,"amount":"24.00",
           "shares":[{"project":"<id>","amount":"24.00"}]},
          {"id":"…","description":"Bread","quantity":1,"amount":"3.50","shares":[]}]}
```

`total` is the sum of the line amounts. Lines keep the order given. `shares` says who or what the
line is for and how much of it: here always nothing, or one share for the whole amount. Each share
has either `person` or `project`, never both.

- `purchase-get {"id":"…"}` prints one purchase in this shape. An unknown id is `not_found`.
- `purchase-list` prints an array of all purchases in this shape, oldest date first; purchases with
  the same date are in the order added.
- `line-assign {"line":"<line id>","person":"<id>"}` (or `"project"`) makes the whole line for that
  person or project, in place of whatever it was for. With neither `person` nor `project`, the line
  is for nobody again. It prints the line, in the shape above.

## Totals

`totals {"currency":"USD"}` adds up every purchase in that currency:

```
{"currency":"USD","total":"35.48","unassigned":"3.50",
 "people":[{"id":"…","name":"Ana","total":"7.98"}],
 "projects":[{"id":"…","name":"Kitchen","total":"24.00"}]}
```

`people` and `projects` list every person and every project, in the order added, also those with
`"0.00"`. `unassigned` is the part of the lines that is for nobody. `people`, `projects` and
`unassigned` always add up to `total`.

## Reading a receipt

A receipt is a text file. Reading it is the job of a reader. There is one reader, called `plain`,
for files like this:

```
merchant: Corner Market
date: 2026-03-14
currency: USD
2 x Oat milk = 7.98
1 x Bread = 3.50
```

Three header lines, then one line per item as `<quantity> x <description> = <amount>`. Empty lines
are skipped. More readers will come later, for other layouts. Readers work on the text they are
given. They never read a photo and never use the network.

`receipt-read {"file":"<path>"}` reads the file and adds the purchase just as `purchase-add` would,
with no line for anybody. It prints the purchase. A file that does not exist is `not_found`. Text
the reader cannot make sense of, or that breaks a rule for purchases, is `invalid_input`.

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
