# Questions, and what was decided

- **Does closing a year close it for every currency?** Yes. The command names a currency for the
  summary, but the ticket speaks of the year. Undone purchases of every currency are cleared.
- **Is the receipt a cleared purchase was read from cleared too?** Yes, it belongs to the purchase
  and holds its contents.
- **What happens to a waiting receipt dated in a closed year?** `receipt-retry` marks it failed, with
  the reason, and goes on with the others. `receipt-read` of such a receipt answers `conflict`.
- **Does `rule-apply` assign lines of a closed year?** No, it passes over them.
- **May returns, gift marks, undo, redo and duplicate-resolve still change a closed year?** Yes, the
  ticket does not forbid them. So a purchase can be undone after closing; it is then not cleared,
  and totals for the year can still change.
- **Which years are accepted?** Any whole number, including the current or a future year. Closing
  cannot be reversed.
- **Backups.** A backup file made before closing still holds the cleared purchases.
