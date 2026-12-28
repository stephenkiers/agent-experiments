# 0016 Duplicates are flagged when added

A new purchase is compared with those already stored, and the flag and its reason are stored with
it. Resolving a case keeps the flag as history and records when a person answered. A purchase
judged a mistake is marked removed; its id, and its lines' ids, are then unknown to every command,
except that `duplicate-resolve` answers `conflict` because it is no longer an open case.

The flag is hidden, and the case is not open, while either purchase is undone, or once the earlier
one is removed. The stored flag is not changed, so it shows again after `redo`. A purchase added
meanwhile is compared only with what is not undone or removed.
