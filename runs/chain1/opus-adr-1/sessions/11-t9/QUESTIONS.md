# Questions

## T9: decimals by currency

**What becomes of a stored yen or won amount that is not whole, such as `"1200.50"`?** The ticket says
that stored amounts keep their value, and also that yen are printed without decimals; here both cannot
be. Decided: whole amounts keep their value exactly. The others are rounded down, and the units left
over go one each, in order, to those that were not whole. So a whole purchase total stays the same, and
shares still add up to their line (100 yen split as 33.34, 33.33, 33.33 is now 34, 33, 33). The old
amount stays in the database in `cents_before`; no command prints it.

**Are shares of a stored dinar line divided again, now that fils exist?** Decided: no. A share of
`"3.34"` becomes `"3.340"`, since stored amounts keep their value. What a return takes off each share is
not stored but worked out when totals are read, so that is now exact to 0.001 dinar, and a person's
total after an old return can differ by a few fils from what was printed before.

**How is a receipt read that was waiting already, and was written with two decimals (`1200.00` in
JPY)?** Decided: by the new rules first; when that fails, with two decimals, provided the currency can hold
the amount. A receipt that begins to wait from now on is read by the new rules only.

**What comes first when `return-add` or `line-split` names a line that does not exist, with decimals
that fit some currency but perhaps not this one (`"12.500"`)?** Decided: `not_found`, because the
currency is not known. When the line exists, it is `invalid_input`, before any `conflict`.
