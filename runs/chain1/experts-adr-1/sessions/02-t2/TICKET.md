# T2: split a line between several people and projects

Until now a line is for one person or one project. Now one line can be shared out.

```
line-split {"line":"<line id>","by":"share",
            "parts":[{"person":"<id>","value":2},{"project":"<id>","value":1}]}
```

`parts` has at least one part. Each part names one person or one project, and a `value`. Nobody is
named twice. The command prints the line, in the same shape as inside a purchase, with one entry in
`shares` for each part, in the order the parts were given:

```
{"id":"…","description":"Dinner","quantity":1,"amount":"10.00",
 "shares":[{"person":"<id>","amount":"6.67"},{"project":"<id>","amount":"3.33"}]}
```

A split takes the place of whatever the line was for before. A later `line-assign` on the line
takes the place of the split.

## The four ways to split

`by` is one of:

| `by` | `value` is | Each part gets |
|---|---|---|
| `share` | a whole number, 1 or more | the line amount × its value ÷ the sum of all values |
| `percent` | a whole number from 1 to 100; the values add up to exactly 100 | the line amount × its value ÷ 100 |
| `quantity` | a whole number, 1 or more; the values add up to exactly the line's quantity | the line amount × its value ÷ the line's quantity |
| `amount` | an amount, such as `"4.25"`; the values add up to exactly the line amount | that amount |

Values that do not follow these rules are `invalid_input`, and the line stays as it was.

## Exact to the cent

The shares of a line always add up to the line amount, to the cent. No cent is lost or made up.

For `share`, `percent` and `quantity`: work out each part and round it down to a whole cent. Then
hand out the cents that are left over, one cent each, to the parts in the order they were given,
starting with the first, until none are left.

Examples:

- `"10.00"` by `share` with values 1, 1, 1 gives `"3.34"`, `"3.33"`, `"3.33"`.
- `"10.00"` by `share` with values 2, 1 gives `"6.67"`, `"3.33"`.
- `"0.05"` by `percent` with values 50, 50 gives `"0.03"`, `"0.02"`.
- `"10.00"` for a quantity of 3, by `quantity` with values 2, 1, gives `"6.67"`, `"3.33"`.
- `"0.01"` by `share` with values 1, 1 gives `"0.01"`, `"0.00"`.

## Everywhere else

`purchase-get`, `purchase-list` and every other command that prints a line show the shares of a
split line. `totals` counts each share for its person or project. `people`, `projects` and
`unassigned` still add up to `total`.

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
