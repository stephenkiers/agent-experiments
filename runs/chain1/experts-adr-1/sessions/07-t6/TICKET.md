# T6: gifts, by year

Some items are bought as gifts. The person wants to see, for each year, what was given to whom.

Being a gift is separate from who the line is for. A scarf can be for the project "Birthdays" and
be a gift to Ana.

## Marking a gift

`gift-mark {"line":"<line id>","to":"<person id>","occasion":"birthday"}` marks the line as a gift
to that person. `occasion` is optional text. It prints the line.

Every line now also has `"gift"`: `{"to":"<person id>","occasion":"birthday"}`, or `null` when the
line is not a gift. `occasion` is `null` when none was given. Marking a line again takes the place
of the earlier mark.

`gift-unmark {"line":"<line id>"}` makes the line not a gift. It prints the line. On a line that is
not a gift it is `conflict`.

An unknown line or person is `not_found`.

## A year of gifts

`gift-year {"year":2026,"currency":"USD"}` prints the gifts whose purchase is dated in that year and
is in that currency:

```
{"year":2026,"currency":"USD","total":"64.00",
 "people":[{"id":"…","name":"Ana","total":"49.00","count":2,
            "gifts":[{"purchase":"…","line":"…","date":"2026-02-03","description":"Scarf",
                      "amount":"30.00","occasion":"birthday"},
                     {"purchase":"…","line":"…","date":"2026-11-30","description":"Book",
                      "amount":"19.00","occasion":null}]},
           {"id":"…","name":"Ben","total":"15.00","count":1,"gifts":[…]}]}
```

- `people` holds only people with at least one gift that year. The largest `total` comes first;
  people with the same total are in the order added.
- `gifts` are oldest date first; gifts with the same date are in the order their lines were added.
- A gift's `amount` is its line amount less what was returned on that line.
- A person's `total` is the sum of their gifts' amounts, and `count` is how many gifts.
  The top `total` is the sum over all people.
- Lines of a purchase that was removed as a duplicate are not counted.

`year` is a whole number from 1900 to 2999; anything else is `invalid_input`. A year with no gifts
prints `"total":"0.00"` and `"people":[]`.

## One person over the years

`gift-person {"person":"<id>","currency":"USD"}` prints one entry for each year in which that person
was given something in that currency, earliest year first:

```
[{"year":2025,"total":"12.50","count":1},{"year":2026,"total":"49.00","count":2}]
```

The totals and counts follow the same rules as `gift-year`.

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
