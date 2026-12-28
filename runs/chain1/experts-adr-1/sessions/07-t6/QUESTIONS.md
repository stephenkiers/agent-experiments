# Questions, and what was decided

**May `occasion` be `null` or blank in `gift-mark`?** No. The ticket calls it optional text, so it is
left out when there is none; `null` or only white space is `invalid_input`. It is limited to 1,000
characters, like other text.

**What does marking a line again with the same person and occasion do?** It prints the line and
records nothing new.

**What happens to a gift mark on a purchase that is removed as a duplicate?** It is kept but leaves
the reports. It is not moved to the original, which may need marking itself.

**Does a return dated in a later year lower the gift in the purchase's year?** Yes. A gift's amount is
its line amount less everything returned on it, so a gift returned in full is listed at `"0.00"` and
counts.

**Does the 1900 to 2999 range limit what `gift-person` lists?** No. It limits only the `year` given to
`gift-year`.
