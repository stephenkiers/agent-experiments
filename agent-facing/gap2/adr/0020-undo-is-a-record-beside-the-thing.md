# 0020 Undo is a record beside the thing

Undoing a purchase, return or rule adds a row that names it, with when and why. `redo` marks that
row as redone and keeps it. The thing itself is never touched, so bringing it back restores it
exactly, in its old place in every order. Reads leave out what has a current undo; `purchase-get`
and `include_undone` are the exceptions. `undo-list` follows the order of the undo rows.

A line of an undone purchase cannot be assigned, split, returned, or marked or unmarked as a gift
(`conflict`), so that `redo`
brings back what was there. Its returns can still be undone and redone. Redoing a return is a
`conflict` when its amount no longer fits what is left of the line.
