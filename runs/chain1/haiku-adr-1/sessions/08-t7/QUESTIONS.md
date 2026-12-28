# Questions and decisions for T7 (undo and backup)

Nobody answered these during the work; each was decided as written here.

1. **`undo-list` as a command.** TICKET.md describes what it prints but does not list it among the
   commands. It is added, and prints `[{"kind","id","why"}]`, with `why` null when none was given.

2. **Redo of a return that would take its line past its amount.** The ticket says redo brings a
   thing back and says nothing about room. Another return may have taken the amount since the
   undo, so redo of a return is refused with `conflict` when the line's returns would exceed its
   amount.

3. **Undone purchases and duplicate cases.** `duplicate-resolve` on an undone purchase is
   `conflict` ("redo it first"). An open duplicate case of an undone purchase is left out of
   `duplicate-list`.

4. **Undone rules and `rule-suggest`.** An undone rule counts as not existing, so `rule-suggest`
   may suggest again a description that only an undone rule fits.

5. **Line commands on undone purchases.** `line-assign`, `line-split` and `return-add` still work
   on a line of an undone purchase, since `purchase-get` still prints it. The purchase stays out of
   every total until it is redone. Refusing these instead would also be consistent with the ticket;
   say if you would rather that.

6. **Concurrency.** undo, redo and the room check in redo read and then write, in separate steps.
   Two runs at the same moment could both pass, as noted for `return-add` in migration 0003.

7. **Backup file layout.** The layout is the engine's own: the raw rows of each table, as JSON,
   under `tables` (see ADR 0020). A restore checks only the outer shape. On Postgres, rows that do
   not fit the tables are `invalid_input` and roll the whole restore back. The stand-in only checks
   that each table is a list.

8. **Backup writes.** A backup overwrites the file directly and is not atomic: a crash while
   writing can leave a partial file. Relative paths are taken from the folder the engine runs in,
   as for `receipt-read`.

9. **Purchase count and totals.** `purchase-count` sums the gross purchase totals and does not net
   off returns; this was already so, and is unchanged. Only undone purchases are left out of it.
