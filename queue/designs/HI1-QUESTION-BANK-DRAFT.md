# HI1 question bank, draft 3: plain questions about a receipt-splitting service

Status: **draft 3 for the owner to confirm, 2026-12-25.** Drafts 1 and 2 are kept unchanged in
`HI1-QUESTION-BANK-DRAFT-1-2.md`.

Why it was rewritten (owner, 2026-12-25): the questions must work for people who are not
technical, and must not lead. Draft 1 asked about mechanisms ("edit in place or add a correcting
entry"). This draft asks about situations ("you fix a wrong amount; what happens to the old one?")
and lets the answer show the mechanism.

**What this does to the owner's own run.** The owner answered draft 1 before this draft existed,
and this draft was written by a model that had read those answers. So the owner's run is a
**pilot**: it shaped the instrument and its numbers are reported as such. The counted test is
other people answering this bank, frozen, without having seen anyone's answers.

## Core description (fixed, the same for everyone)

One small service that does one thing. For each purchase it records what the purchase contained,
item by item from its receipt, and who or what each item was for. An item, or part of one, can be
put against people and against projects (a restaurant bill among the people who ate; a
hardware-store trip against a renovation). Other tools call it; it is not a whole finance
application. All data in the study is made up.

## How a person answers

- **Part A first, in their own words,** spoken or typed, before seeing any options. Options lead,
  so the open telling comes first and is kept.
- **Part B:** situations. Options are shown in shuffled order. Every question also accepts "in my
  own words" and "no opinion, let the builder decide". "No opinion" is a real answer: it marks a
  decision where this person does not need to matter.
- **Part C:** builder questions. Anyone may skip the whole part.
- Whoever collects the answers may ask one neutral follow-up when an answer is unclear ("what
  would you want to see happen?") and may never suggest an answer.

## Part A: in your own words

A1. Think of a receipt you would actually use this for. Walk through what you would do with it,
    and what you want to end up with.
A2. What should this tool never do?
A3. What is somebody else's job, not this tool's?

## Part B: situations

What it covers

1. A purchase you don't want to break down at all. Does this tool still keep it? (a) no, only
   purchases I break down (b) yes, every purchase
2. "How much did we spend on food this month?" (a) this tool answers that (b) another tool's job
3. A receipt in another currency: (a) not needed (b) just note which currency (c) convert with a
   rate I give (d) look the rate up
4. A cost that repeats, like rent, a subscription or a usual order: (a) I enter it each time
   (b) I save a pattern and apply it (c) it is applied for me
5. Bank or card statements: (a) this tool does not read them (b) it reads them

Receipts

6. Getting the items off a receipt: (a) I type them in (b) this tool reads the receipt, text or
   photo, itself (c) something else reads it and hands the items over
7. The original receipt: (a) not kept (b) kept as a file; the tool remembers where (c) kept inside
   the tool's own data (d) the file is kept and the items are stored in the tool's data
8. A line on the receipt can't be read: (a) best guess, and tell me (b) ask me (c) leave it with
   nobody's name on it

Who and what things are for

9. The people you put items against: (a) I type a name each time (b) a saved list (c) a saved list
   with groups such as a household or a trip (d) they come from a list of people kept somewhere
   else
10. Labels besides people and projects, such as "gift" or "work": (a) none (b) ones I make up
    (c) a fixed set
11. The tool has seen you put the same item against the same person many times: (a) I still do it
    each time (b) it suggests, I confirm (c) it does it, I correct when wrong
12. If it suggests, it goes by: (a) only what I have done before (b) rules I write (c) what is
    usual for people of that age or kind

Splitting

13. Two people shared one item and you gave no amounts: (a) split equally (b) ask me (c) refuse
14. 10.00 among three people: (a) one person takes the extra cent (b) keep the fraction and round
    later (c) ask me for the exact amounts
15. You put someone's name on an item. Do they now owe the person who paid? (a) yes (b) no, it is
    only a record of who it was for (c) only if I say so
16. Working out who should pay whom: (a) suggest the fewest payments (b) show what each person's
    items add up to, nothing more (c) not this tool's job

Mistakes and changes

17. You fix a wrong amount from last week. The old version: (a) is gone (b) is kept where I can
    look it up (c) is never touched; the fix is added on top of it
18. You remove an entry: (a) gone (b) hidden, and I can get it back (c) can't be removed
19. Months later, after everyone has squared up, you change an old entry: (a) allowed, no fuss
    (b) allowed, and the change is recorded (c) not allowed
20. A purchase dated next week: (a) fine (b) refused (c) accepted, but does not count until then
21. A price typed as a negative number: (a) refused (b) treated as a refund (c) ask me
22. You tell it something it does not understand: (a) best guess, and say what was guessed
    (b) ask me (c) refuse and show an example

Safety

23. Does anything ever leave your computer? (a) never (b) only when I ask for it (c) it may
24. Backups: (a) I look after that myself (b) it keeps a copy before a big change (c) it exports
    when I ask

Words

25. The two sides of money, on screen: (a) owes / is owed (b) debit / credit (c) plus / minus

## Part C: builder questions (skip if you like)

26. How other programs use it: (a) a command run on the same machine (b) over the network (HTTP)
    (c) a library loaded inside another program (d) a tool interface for agents
27. Where the data is kept: (a) one small database file (b) a database server shared with other
    tools (c) plain-text files (d) one JSON file
28. Money is stored as: (a) whole cents (b) decimals (c) units smaller than a cent
29. A split is stored as: (a) exact amounts that must add up (b) weights such as 2:1:1
    (c) percentages (d) any of these
30. When an item is split, the records are: (a) one record carrying the shares (b) new records
    that replace the original, which is kept and marked as replaced
31. An entry's id: (a) a running number (b) a random id (c) date plus a short name
32. Output for other programs: (a) none (b) JSON when asked (c) always JSON
33. Language: (a) Python (b) TypeScript (c) Rust (d) Go
34. Outside libraries: (a) none (b) a few well-known ones (c) whatever is quickest
35. The things the service depends on (storage, the clock, a receipt reader, outside libraries):
    (a) passed in from outside so each can be swapped (b) created where they are used (c) shared
    globals (d) whatever is shortest
36. Tests: (a) none at first (b) the money maths only (c) every command (d) written first, before
    the code
37. Where records of people live: (a) in this service (b) in another service; this one keeps only
    their ids
