# CHAIN1: the ten decisions

Drafted by the runner on 2026-12-27 from what the owner has said. The owner skimmed the ten on
2026-12-27 and changed 0001, 0008 and 0009; the rest were agreed as drafted. In the `adr` cells each section below becomes one file in `docs/adr/`, word for
word, with no status, date, history or amendment section. `none` cells never see this text.

The marker "checked" means a script can test the final tree for it (8 of the 10).

## 0001 What is core, and what plugs into it

The whole thing is the product: the data model, the logic, and whatever a person sees and uses. No
part is the important one. They are kept apart so each can be done well. The core records what each
purchase contained and who or what each item was for, and works out the amounts. Reading a receipt,
talking to any outside service, and the command line or any other front end plug into it from
outside. The core never imports a plug-in; a plug-in imports the core.

## 0002 Money is whole cents (checked)

Every amount is stored and calculated as a whole number of cents: two decimal places, for every
currency, with the currency code beside it. No floating-point number ever holds money. When an
amount is divided, the parts add up to the whole exactly, and the rule for the leftover cent is
written in one place.

## 0003 Storage sits behind one interface (checked)

All reading and writing of stored data goes through one storage interface, in one folder. No SQL
and no database client appears anywhere else. The logic can be run and tested against an in-memory
stand-in for that interface.

## 0004 The schema changes only by numbered migrations (checked)

The database is created and changed by numbered migration files, applied in order and recorded as
applied. A migration that has been merged is never edited; a later change is a new migration.

## 0005 Nothing is deleted (checked)

A record that is removed, undone or replaced is marked and kept, with when and why. No command
removes a row for good. Lists leave marked records out unless asked for them.

## 0006 Every automatic decision keeps its reason (checked)

When the engine decides something itself (a rule assigns an item, a duplicate is flagged, a
leftover cent is placed), it stores what decided it and why, so a person can later see the reason
and overrule it. A person's own choice always wins over an automatic one.

## 0007 Outside services are passed in, each with a stand-in (checked)

Anything outside the process (a receipt reader, a clock, an id source) is reached through an
interface that is passed in where it is used. Each has a stand-in used by the tests. When an
outside service fails, the engine says so and keeps what it has; it never guesses.

## 0008 One concern per module, files kept short (checked)

Each source file does one job that its name states. About 300 lines is the guide for a source file.
One that grows past that is split by concern, not by size. The guide is the spirit, not a law: a
file may be longer when splitting it would make the code worse, and it says why at the top.

## 0009 The command contract changes on purpose, never by accident (checked)

A command, option or output field that has shipped keeps its name and meaning until a ticket says
to change or remove it. Trimming is fine when it is asked for. Nothing is renamed, removed or
changed in meaning as a side effect of other work.

## 0010 These records are the current truth

Each record states what is true now. When a decision changes, its record is overwritten to say the
new thing; when a new decision is made, a record is added. No record carries a status, a history
or an amendment. Git holds the history.
