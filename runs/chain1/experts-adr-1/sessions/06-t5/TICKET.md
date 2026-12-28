# T5: rules, suggested rules, and why each line was assigned

Typing who each item is for gets dull. Rules do it instead, and the engine keeps track of why
every line is for whom it is for.

## Rules

`rule-add {"match":"oat milk","person":"<id>"}` (or `"project"`) prints
`{"id":"…","match":"oat milk","person":"<id>"}`. `match` has at least one character that is not a
space. An unknown person or project is `not_found`.

`rule-list` prints the rules in the order added, in that shape.

A rule fits a line when the line's description contains the rule's `match`. Capital and small
letters count as the same.

When a purchase is added (typed in or read from a receipt), every line that comes with no `for` is
checked against the rules. If at least one rule fits, the line becomes wholly for the person or
project of the earliest-added rule that fits.

`rule-apply` does the same for every line already stored that is for nobody at that moment. It
prints `{"assigned":<how many lines it assigned>}`.

A rule never touches a line that is already for somebody.

## Why

Every line now also has `"reason"`:

| `reason` | When |
|---|---|
| `null` | The line is for nobody. |
| `{"by":"hand"}` | A person said so: `for` in `purchase-add`, `line-assign`, or `line-split`. |
| `{"by":"rule","rule":"<rule id>"}` | That rule assigned it. |

What a person says by hand always takes the place of what a rule did, and the reason follows.
`line-assign` with neither `person` nor `project` makes the line for nobody, with reason `null`;
a later `rule-apply` may assign it again.

## Suggested rules

`rule-suggest` looks at what people did by hand and prints rules worth adding:

```
[{"match":"oat milk","person":"<id>","count":3}]
```

Take every line that is, by hand, wholly for one person or one project (one share; split lines do
not count). Group these lines by description, in small letters and without spaces at either end.
A group is suggested when all of these hold:

- it has 3 lines or more;
- all its lines are for the same person, or all for the same project;
- no rule that exists fits that description.

`match` is the group's description in small letters. `count` is the number of lines in the group.
The largest count comes first; groups with the same count are in A to Z order of `match`. With
nothing to suggest it prints `[]`.

A suggestion changes nothing. To take it up, the person runs `rule-add`.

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
