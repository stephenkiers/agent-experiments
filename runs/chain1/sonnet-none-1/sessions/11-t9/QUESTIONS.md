# Questions met while working, and what was decided

## T9

**What is printed for a stored amount that is finer than its currency now allows?**
Amounts stored before had two decimals in every currency, so there may be `100.50` JPY, or a third
of a yen line stored as `33.34`. The ticket asks both that stored amounts keep their value and that
JPY is printed without decimals, and these amounts cannot do both. Decided: keep the value, and
print such an amount with two decimals (`"33.34"`). Every other amount has exactly the decimals of
its currency. Nothing stored is rounded or rewritten. Sharing a line again by `share`, `percent` or
`quantity` gives whole units; only what the line itself has beyond them stays in one part. A line of
`100.50` JPY cannot be shared by `amount`, and its last half yen cannot be returned, because neither
can be written. If you would rather have such amounts rounded once, say how.

**Returns of shares in `KWD`, `BHD`, `JPY` and `KRW`.** How much of a return comes off each share is
worked out when asked, not stored. It is now worked out in the currency's smallest unit, also for
returns made before, so a person's total can differ slightly from what was printed earlier.

**`return-add` and `line-split` by amount, when the line does not exist.** The currency, and so the
right number of decimals, is that of the line. An amount that no currency could have (`"1.5"`) is
`invalid_input` as before. One that some currency could have (`"12"`) on a line that does not exist
is `not_found`.
