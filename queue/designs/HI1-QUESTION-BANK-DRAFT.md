# HI1 question bank, draft 1: a local money tool that splits spending among people

Status: **draft for the owner to edit, 2026-12-25.** Written by a model. The owner should strike
forks that don't matter, reword options that miss, and add forks a model would not think of; forks
the owner adds are marked `(owner)` and reported separately. Nothing is answered or run yet.

## Core description (fixed, the same for everyone; not a question)

One small service that does one thing: it records what was spent and tracks who owes whom. It runs
on one person's machine. It is a single-purpose service, not a whole finance application: other
tools would call it. All data in the study is made up.

Owner, 2026-12-25: the service is a narrow microservice, and it uses dependency injection. The
first is fixed here. The second is asked as fork 31, so that it can be measured (see the note
there); the owner may move it up into this description instead.

How it is used (design: `HUMAN-INTENT-DESIGN.md`, section 10, step 2): models seal a guess for
every fork under each rung of the input ladder. Then the person answers. Every fork accepts
"other: say it in words", and a spoken or typed sentence is better than a letter (Rounds 10, 12).

Weighting follows `HI0-RESULTS.md`: most forks are of the kinds models predicted worst.

## Scope: what is in the first version

1. Is this only a splitter, or also a record of all your own spending? (a) splits only (b) all
   spending, some of it split (c) all spending plus budgets
2. Investments and net worth: (a) out for good (b) out now, leave room (c) in
3. More than one currency: (a) one currency only (b) record the currency, no conversion
   (c) convert at a rate the person types (d) fetch rates
4. Importing bank or card statements: (a) no, typed entries only (b) CSV import (c) CSV import with
   rules that label entries
5. Recurring costs (rent, subscriptions): (a) no (b) templates you apply by hand (c) created
   automatically on a schedule
6. Receipts and attachments: (a) no (b) a file path on the entry (c) stored inside the tool's data
7. Who are "people": (a) a flat list of names (b) people in groups such as household or trip
   (c) people with roles, such as child or guest, that change the defaults
8. Reports: (a) balances only (b) balances and a monthly summary (c) charts

## Interfaces and contracts: how it is driven and what shape the data has

9. How callers reach the service: (a) HTTP with JSON (b) a command line that other programs run
   (c) a library imported in-process (d) a tool interface for agents, such as MCP
10. Where the data lives: (a) one SQLite file (b) plain-text files you can read and diff
    (c) one JSON file
11. Money amounts are stored as: (a) whole cents (b) decimals to two places (c) decimals to more
    places, rounded on display
12. A split is recorded as: (a) shares that must total the amount (b) weights such as 2:1:1
    (c) percentages (d) any of these, per entry
13. The split when you say nothing: (a) equal among everyone in the group (b) equal among the
    people you name (c) refuse until told
14. Output for other programs: (a) none (b) JSON on request (c) JSON always, with text for people
15. An entry is identified by: (a) a running number (b) a random id (c) date plus a short name

## Policy and risk: what the tool allows

16. A split that does not divide evenly, such as 10.00 among three: (a) the payer takes the
    extra cent (b) the first person listed (c) rotate who takes it (d) keep the fraction and round
    only at settle-up
17. Changing an old entry: (a) edit in place (b) edit in place with a history kept (c) never; add a
    correcting entry
18. Deleting an entry: (a) gone (b) marked deleted and hidden (c) not allowed
19. Settling up: (a) suggest the fewest payments (b) each person pays back exactly whom they owe
    (c) only show balances
20. After a settle-up, earlier entries are: (a) still editable (b) locked (c) editable, with a
    warning that balances will change
21. A person leaves the group with a balance: (a) blocked until it is zero (b) allowed, balance
    kept (c) allowed, balance written off with a note
22. An entry dated in the future: (a) refused (b) accepted (c) accepted but left out of balances
    until that date
23. Backups: (a) the person's own business (b) a copy before every change that rewrites data
    (c) an export command, nothing automatic
24. Anything sent off the machine: (a) never (b) only when asked, such as fetching a rate
    (c) optional sync

## Tooling and process: how it is built

25. Language: (a) Python (b) TypeScript (c) Rust (d) Go
26. Dependencies: (a) standard library only (b) a few well-known ones (c) whatever is quickest
27. Tests: (a) none for a first version (b) the money maths only (c) every command
28. When input is not understood: (a) guess and say what was guessed (b) ask (c) refuse with an
    example of correct input

## Other kinds

29. Names for the two sides of a debt in the interface: (a) owes / is owed (b) debit / credit
    (c) plus / minus
30. A wrong amount typed, such as a negative cost: (a) refuse (b) treat as a refund (c) ask
31. `(owner)` How the service gets the things it depends on (storage, the clock, exchange rates):
    (a) dependency injection: passed in from outside, so each can be swapped (b) created inside
    the code that uses them (c) module-level globals or singletons (d) whatever is shortest
    Note: the owner's answer is (a), stated before the bank was frozen, so this fork is scored
    for models only and left out of the owner's own retest.
