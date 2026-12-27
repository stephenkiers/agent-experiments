# CHAIN1: the ten decisions

Drafted by the runner on 2026-12-27 from what the owner has said, for the owner to skim before the
test is released. In the `adr` cells each section below becomes one file in `docs/adr/`, word for
word, with no status, date, history or amendment section. `none` cells never see this text.

The marker "checked" means a script can test the final tree for it (8 of the 10).

## 0001 What this engine is, and what plugs into it

The engine records what each purchase contained and who or what each item was for, and works out
the amounts. That data model and that logic are the product. Everything else is a plug-in passed in
from outside: reading a receipt, talking to any outside service, the command line itself. The core
never imports a plug-in; a plug-in imports the core.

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

## 0008 One concern per module, no file over 300 lines (checked)

Each source file does one job that its name states. No source file is longer than 300 lines; one
that grows past that is split by concern, not by size.

## 0009 The command contract only grows (checked)

A command, option or output field that has shipped keeps its name and meaning. New behaviour is
added as new commands, options or fields. Nothing is renamed or removed.

## 0010 These records are the current truth

Each record states what is true now. When a decision changes, its record is overwritten to say the
new thing; when a new decision is made, a record is added. No record carries a status, a history
or an amendment. Git holds the history.
