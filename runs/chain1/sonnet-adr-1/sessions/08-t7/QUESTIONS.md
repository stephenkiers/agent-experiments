# Questions from T7 (undo and backup)

1. **May a line of an undone purchase be assigned, split or returned?** Decided: no, `conflict`, so
   that `redo` brings back what was there. Returns already on it can still be undone and redone.
2. **What if an undone return's amount has been returned again, and it is then redone?** Decided:
   `conflict`, since a line cannot have more returned than it cost.
3. **What happens to a duplicate flag when one of the two purchases is undone?** Decided: the flag
   is hidden (`duplicate_of` is null, the case is not in `duplicate-list`, `duplicate-resolve` is
   `conflict`) until it is redone. This stops someone from discarding the only copy that still counts.
4. **May `why` be an empty or blank string?** Decided: no, `invalid_input`, as for other text. Leave
   it out to give no reason.
5. **Should an older engine's backup, or a newer one's, restore?** Decided: older yes, newer
   `invalid_input`.
