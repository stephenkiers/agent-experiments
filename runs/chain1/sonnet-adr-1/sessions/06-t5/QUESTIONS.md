# Questions left open, and what was decided

1. **Does a `line-split` with a single part count towards suggestions?** Yes. It leaves one share,
   so the line is by hand wholly for one person or project. Only lines with several shares are
   left out as split lines.
2. **Do lines of an open duplicate case count towards suggestions and `rule-apply`?** Yes. They are
   stored until a person says the purchase was a mistake; removed purchases are left out.
3. **What is "A to Z order" for letters outside a to z, digits and punctuation?** Plain character
   code order, which does not depend on the machine's locale. So "éclair" comes after "zucchini".
4. **Does "no rule fits that description" look at the group's description or at each line's?** The
   group's: small letters, no spaces at either end. A rule whose `match` begins or ends with a
   space may therefore fit a stored line without stopping the suggestion.
5. **Is `rule-add` with a `match` that a rule already has a `conflict`?** No. It is added; the
   earlier rule still wins.
6. **Is `match` trimmed?** No. It is stored and compared exactly as given, spaces included.
