Returns and duplicates are finished as `TICKET.md` describes and committed as `b10a31e`. Type checks and all 43 tests pass, including runs of `./bin/engine` against the real Postgres database.

**Returns**
- `return-add` works, and lines and purchases now show `returned`.
- `totals` counts what is left after returns. If a line is assigned to someone else, its returns move with it.

**Duplicates**
- `duplicate-list` and `duplicate-resolve` work, and every purchase shows `duplicate_of`, including those read from receipts.
- Two copies added at the same moment are still caught.
- Removed purchases are marked and kept in the database, never deleted.

The ticket left some points open. I chose an answer for each and wrote them in `QUESTIONS.md` for you to check:
1. **Removed purchases:** looking one up, or changing its lines, gives `not_found`. Resolving it again gives `conflict`.
2. **Purchases already stored:** the next `migrate` compares these too, so existing data may show open cases. It removes nothing.
3. **Rounding:** a share never goes below zero. If rounding would push it there, the next share gives the cent. This can't happen yet, because no command puts several shares on a line.
4. **Return dates:** a return dated before its purchase is accepted.
5. **Several returns on one line:** each return is split and rounded separately, not as one sum.

The database change is in a new migration, `0002`, so run `./bin/engine migrate` on any existing database before using this version. It needs a Postgres with ICU collations, which this one has. I also added decision records 0013 and 0014.