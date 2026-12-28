- **Undone is a reversible state, separate from "removed".** A duplicate dropped with `keep:false` stays gone: it gives `not_found` to `undo` and `redo`, and never shows in `include_undone` or `undo-list`. Undone state must be honoured by every read path: list, search, count, `totals` (including return totals), `rule-apply`, `rule-suggest`, copy detection and `duplicate-list`.

- **Changes to an undone purchase are refused.** `line-assign`, `line-split`, `return-add` and `duplicate-resolve` on it give `conflict`, not `not_found`, because it exists and `purchase-get` prints it. `undo`/`redo` of one of its returns is still allowed, and undoing or redoing the purchase never changes its returns' own undone state.

- **`redo` of a return can be impossible.** If its amount has since been returned again, so that the line's live returns would exceed the line amount, give `conflict` and change nothing. `return-add` and every `returned` figure count only returns that are not undone.

- **Duplicate cases follow what is live.** A case is absent from `duplicate-list`, and resolving it is `conflict`, while either the copy or its original is undone, so nobody is asked to drop a purchase as a copy of one that is gone. Keep the stored `duplicate_of` unchanged, and still print it, so `redo` reopens the case exactly; new purchases are compared only with live ones.

- **An undone rule behaves as if absent from future decisions only.** It is skipped by `purchase-add`, `rule-apply` and `rule-suggest`'s "already covered" check, while lines it assigned keep their shares and `reason` naming it. `redo` restores its original priority (order added, not redo time) and reassigns nothing.

- **`undo`/`redo` input is strict.** Exactly one of `purchase`, `return`, `rule` must be present, as a string, otherwise `invalid_input`; an id of another kind is `not_found`. `why`, if given to `undo`, follows the existing non-blank `text` rule (`null` is invalid), and `redo` ignores it like any unknown field.

- **`undo-list` shows only things explicitly undone, oldest undo first.** Order by a stored undo sequence, not by id or timestamp. After `redo` and a new `undo`, the item goes to the end with only the new `why` (or `null`).

- **`include_undone` belongs to `purchase-list` only** and must be a boolean if present; search and count ignore it. Every printed purchase, from any command, carries `undone`, and an undone one is printed with its lines, totals and live returns as usual.

- **A backup holds the whole state, not the visible state.** That includes removed purchases, duplicate links, rule reasons, undone flags with `why` and undo order, and the id sequence position, so ids given out after a restore never repeat ones the source had given out.

- **Restore is all or nothing, with a fixed check order.** First the file (`not_found`, then `invalid_input` for a directory, non-backup, truncated or damaged file, using a format marker, version and checksum), then the database (`conflict` if any person, project, purchase, rule or other record exists, even an undone or removed one). The 1 MiB receipt limit must not apply.

- **A failed backup must not destroy the previous good one.** Write to a temporary file beside the target and rename it over, from one consistent database snapshot. An unwritable path, a missing folder or a directory target is `invalid_input`, and the printed `file` is the path exactly as given.

- **Upgrading keeps existing data unchanged.** A new appended migration leaves everything already stored as not undone, and `migrate` alone on a new database must still count as empty for `restore`.