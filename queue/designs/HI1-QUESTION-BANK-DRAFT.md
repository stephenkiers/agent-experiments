# HI1 question bank, draft 1: a local money tool that splits spending among people

Status: **draft 2 for the owner to confirm, 2026-12-25.** Written by a model. The owner should strike
forks that don't matter, reword options that miss, and add forks a model would not think of; forks
the owner adds are marked `(owner)` and reported separately. Nothing is answered or run yet.

## Core description (fixed, the same for everyone; not a question)

Rewritten on 2026-12-25 from the owner's spoken description, after the owner read draft 1. Draft 1
described a tool that "tracks who owes whom"; the owner's need is different.

One small service that does one thing. For each transaction it records what the transaction
contained, as line items taken from its receipt, and who or what each item was for. An item, or
part of an item, can be assigned to people and to projects (a restaurant bill among the people who
ate; a hardware-store purchase to a renovation). It is a narrow service that other tools call, part
of a larger personal finance setup, not a whole finance application. All data in the study is made
up.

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

## Forks added from the owner's description

Forks 1 to 31 are worded as in draft 1, before the owner answered (fork 9 and fork 31 were changed
earlier the same day, also before any answer). Forks 32 to 36 were written **after** the owner's
spoken answers, from things the owner raised. Their options were written by a model that had seen
the answer, so they are reported separately from 1 to 31.

32. `(owner)` Getting line items out of a receipt (text or a photo): (a) built into this service
    (b) done by a parser that is passed in, so it can be swapped (c) not this service's job;
    callers send line items already extracted
33. `(owner)` Suggesting who an item is for, from what the person has done before: (a) not in
    (b) built-in rules the person writes (c) a separate service that is passed in (d) in, but
    every suggestion must be confirmed
34. `(owner)` Splitting one line item between people: (a) not allowed; whole items only (b) new
    records with exact amounts replace the original, which is kept and marked superseded (c) one
    record that carries shares
35. `(owner)` Where the records of people live: (a) in this service (b) in another service; this
    one keeps only their ids (c) names typed as free text on each item
36. `(owner)` Does assigning an item to someone mean they owe money? (a) yes, always (b) never; it
    is attribution only (c) only when marked as owed

Some of forks 1 to 31 assume debts are settled inside this service (19, 20, 21). They stay as
written; "outside this service" is a valid answer in words.
