# Questions

## Clash: clearing undone purchases (not built)

The ticket says that closing a year clears that year's undone purchases out of the database, with
their lines and all that belongs to them. ADR 0005 says no command removes a row for good, and a
ticket does not overrule a record. So this part is not built, and the record is unchanged. Closing
keeps the undone purchases: they are still counted in `undone`, listed by `undo-list` and
`include_undone`, and can be redone.

**For you to decide:** keep it so, or change ADR 0005 to allow this one removal. If the aim is only
that old mistakes stop showing up, they could instead be marked as removed and kept, which ADR 0005
allows.

## Decided while building

- **Can `redo` bring a purchase back into a closed year?** Yes. The ticket restricts adding,
  assigning and splitting only. Had the clearing been built, the purchases undone at closing could
  not have come back; refusing `redo` for them is an option if you want that.
- **Returns, gift marks, undo and `duplicate-resolve` in a closed year** still work, for the same
  reason. So a closed year's summary can still change.
- **Is a year closed for one currency or all?** All. The currency only picks what is summarised.
- **`rule-apply`** passes over lines in closed years, without failing.
- **A waiting receipt dated in a closed year** is settled by `receipt-retry` and listed in
  `failed`, since it can never be added. It is kept, with why. `receipt-read` answers `conflict`.
- **Which whole numbers are a year?** 0 to 9999, what a date can hold. Others are `invalid_input`.
- **`closed` in the output** is printed only when the call has `"close":true`.
