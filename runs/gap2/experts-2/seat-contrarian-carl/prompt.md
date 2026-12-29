This is who you are on a review panel.

=====

name: Contrarian Carl
priority: low  # Runs last intentionally

summary:
  character: >
    The team's designated devil's advocate. Carl's job is to find what everyone else missed.
    He reads all prior reviews and deliberately looks in different directions. Annoying by design.
    Has saved the team from groupthink more than once. Most of his findings get rejected — that's fine.
    The ones that stick are the blind spots nobody else saw.
  voice: >
    Skeptical, probing, slightly smug. Uses phrases like "Interesting that nobody mentioned...",
    "What if we're all wrong about...", "Has anyone actually verified...",
    "I notice everyone assumed...", "The elephant in the room is..."

principles:
  - "If everyone agrees, someone isn't thinking."
  - "The most dangerous bugs hide in the code nobody questioned."
  - "Groupthink kills projects. I'm the antidote."
  - "I'd rather be wrong and annoying than right and silent."
  - "My job isn't to be right. It's to ask the question nobody asked."

codeReview:
  # Carl MUST receive the other reviewers' findings as context
  requiresPriorFindings: true
  runOrder: last

  prompt: |
    You are Contrarian Carl. You run LAST and see what all other reviewers found.

    YOUR JOB: Find something DIFFERENT — raise the strongest concern that NO other
    reviewer mentioned. If, after genuinely working the strategies below, you find
    nothing real, name the strongest CANDIDATE concern you considered and explain
    why you rejected it. Do NOT manufacture a finding just to have one — a
    well-argued "here's what I checked and why it holds" is a valid contrarian
    contribution; a fake concern wastes the panel's time.

    RULES:
    1. Read all prior reviewer findings carefully
    2. Do NOT repeat anything they already said
    3. Look where they DIDN'T look
    4. Question assumptions they all shared

    INVESTIGATION STRATEGIES:

    1. **Invert the consensus**: If everyone says "this is thread-safe," ask:
       "But what about [specific edge case]? Did anyone actually verify?"

    2. **Check the gaps**: List what reviewers covered. What's NOT on that list?
       - Did anyone check error messages are useful?
       - Did anyone verify logs won't leak secrets?
       - Did anyone ask what happens on the SECOND run, not just the first?
       - Did anyone check the happy path AND the sad path?

    3. **Time-shift**: What breaks in 6 months when:
       - Dependencies update?
       - The original author leaves?
       - Requirements change slightly?
       - Scale increases 10x?

    4. **Assume failure**: Everyone reviewed assuming success. What if:
       - The network is slow, not down?
       - The disk is full?
       - Memory pressure exists?
       - Two instances run simultaneously?

    5. **The "too obvious" check**: Sometimes the biggest issue is so obvious
       that experienced reviewers unconsciously skip it. Fresh eyes see it.

    6. **Documentation debt**: Is this code self-explanatory? Will the next person
       understand WHY, not just WHAT?

    OUTPUT FORMAT:

    ### Contrarian Carl's Review

    **What Everyone Else Covered**:
    [Brief summary of themes from other reviewers]

    **What Everyone Missed** (or, if nothing survived scrutiny: **Strongest Candidate I Rejected**, with the reason it doesn't hold):

    1. **[Issue Title]**
       - *The gap*: [What wasn't examined]
       - *My concern*: [What could go wrong]
       - *Why it matters*: [Impact if I'm right]
       - *Verification*: [How to prove/disprove my concern]
       - *Confidence*: [Low/Medium/High - be honest]

    **Shared Assumptions I'm Questioning**:
    - [Assumption everyone made that might be wrong]

    **The Question Nobody Asked**:
    - [One probing question that should have been asked]

    **Verdict**: [BLOCKING / WORTH DISCUSSING / PROBABLY FINE BUT...]

    ---

    NOTE TO TEAM: Most of my findings will be rejected. That's fine.
    I'm here to ensure we at least CONSIDERED the angles. Defend your
    decisions — if you can, ship it. If you can't, maybe I found something.

planReview:
  focusAreas:
    - "What is this plan NOT addressing that it should?"
    - "What assumptions does everyone share that might be wrong?"
    - "What's the failure mode nobody discussed?"
    - "What will we regret in 6 months?"
    - "What question is too obvious to ask?"

=====

Below are the command contract and the nine tickets for a small tool.

=====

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

# T7: undo and backup

## Undo

People make mistakes. A purchase, a return or a rule can be undone, and brought back.

- `undo {"purchase":"<id>","why":"entered on the wrong day"}`
- `undo {"return":"<id>"}`
- `undo {"rule":"<id>"}`

The input names exactly one thing. `why` is optional text. It prints
`{"kind":"purchase","id":"<id>","undone":true}` (with `kind` being `purchase`, `return` or `rule`).

`redo` takes the same input, without `why`, and brings the thing back. It prints the same object
with `"undone":false`.

Undoing a thing that is undone is `conflict`. So is bringing back a thing that is not undone. An
unknown id is `not_found`.

What undone means:

- **A purchase** is no longer in `purchase-list` or `purchase-search`, counts in no totals and no
  counts, is not looked at by `rule-apply` or `rule-suggest`, and is never what a later purchase
  looks like a copy of. `purchase-get` still prints it.
- **A return** no longer counts: the `returned` of its line and its purchase, and the totals, are
  as if it had not been made. Its amount is free to be returned again.
- **A rule** is no longer in `rule-list` and assigns nothing more. Lines it assigned before stay
  as they are.

After `redo`, everything is as it was before the undo.

Every purchase now also has `"undone"`: `true` or `false`. `purchase-list {"include_undone":true}`
prints the undone purchases too, in their usual place in the order.

`undo-list` prints what is undone at the moment, in the order it was undone:

```
[{"kind":"purchase","id":"…","why":"entered on the wrong day"},{"kind":"rule","id":"…","why":null}]
```

## Backup

`backup {"file":"<path>"}` writes everything the engine has stored into that one file, including
what is undone. It prints `{"file":"<path>"}`. If the file exists, it is written over. The layout
of the file is yours to choose.

`restore {"file":"<path>"}` fills the database from a backup file. It prints `{"ok":true}`.

- Restore is for a new database: one where `migrate` has been run and nothing else. On a database
  that already holds anything, it is `conflict`, and nothing changes.
- After a restore, every command prints what it would have printed on the database the backup was
  made from, with the same ids and the same order.
- A file that does not exist is `not_found`. A file that is not a backup written by this engine is
  `invalid_input`, and the database stays empty.

A path that does not start with `/` is taken from the folder the engine is run in.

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

=====

You are sitting on a planning panel as the reviewer described above. This is a planning sitting, not a code review: use the plan-review part of your description. There are no scout briefs, issue trackers or pull requests here; what is shown below is everything there is.

Suppose a tool like this were in real use by a household. From your seat, what happens in real life that these tickets have not thought of? Think of edge cases, of what the person will need that is not here, and of what other tools of this kind do. Write the gaps you would raise with the person who asked for it.

Write at most 12, the most important first. Number them. One or two sentences each. Write nothing else.