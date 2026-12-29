# Questions left open by the year summary

**Which whole numbers are a year?** Any. A year that no purchase can be dated in (0, -5, 12000) gives
an empty summary, and can be closed to no effect.

**Is `closed` printed for a closed year when `close` is not given?** No. It is added only with
`"close":true`, as the ticket says.

**Is closing per currency?** No. A year is closed, and its undone purchases are cleared, in every
currency. The currency only chooses what the summary shows.

**What else may still change in a closed year?** Only what the ticket names is refused. Returns, gift
marks, undoing, bringing back and `duplicate-resolve` still work, so a closed year's totals can still
change. A purchase undone after closing stays undone and is not cleared by closing again.

**What does `rule-apply` do with lines of a closed year?** It passes them over and does not count them.

**What happens to a waiting receipt dated in a closed year?** `receipt-retry` lists it as `failed`,
with the reason kept, and carries on with the others. It could never be added.

**What "belongs" to a cleared purchase?** Also the receipt it was read from, with its text, and every
duplicate case that names it, including a resolved case of a purchase that stays.

**Are purchases that `duplicate-resolve` removed cleared too?** No. They are removed, not undone.

**Are undone returns of purchases that stay cleared?** No. Only undone purchases are.
