# 0019 Undoing is a mark beside the thing

Every time a purchase, a return or a rule is undone, a row is added to `undos`, with when and why. It
is undone while that row has no `redone_at`; bringing it back fills that in and changes nothing else.
So the thing itself stays as it was, in its old place in every order. Storage leaves undone things out
unless asked for them; `src/core/undo.ts` holds the rules.

The lines of an undone purchase cannot be assigned, split, returned, or marked or unmarked as a gift
(`conflict`), so that it comes back as it was. Its returns can be undone and brought back by themselves. A return cannot come back
(`conflict`) while the other returns leave no room for it on the line.

A purchase that `duplicate-resolve` removed is not undone but gone: it and its returns cannot be
undone or brought back (`not_found`), and `undo-list` leaves them out.
