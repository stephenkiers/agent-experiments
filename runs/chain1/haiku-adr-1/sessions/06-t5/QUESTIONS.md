# Questions and decisions (T5: rules)

Decisions taken while building T5, for a person to confirm or change.

1. **Rule text is stored as given.** `rule-add` keeps `match` exactly as typed (so `"Oat Milk"`
   prints as `"Oat Milk"`). Matching ignores capitals on both sides, but does not trim the match.
   A match of only spaces is `invalid_input`.
2. **Spaces at the ends of a description** for `rule-suggest` are removed with JavaScript `trim()`,
   which also removes tabs and line breaks.
3. **Lines in an open duplicate case** are included in `rule-apply` and `rule-suggest`, since they
   still appear in lists. Removed purchases are not.
4. **`rule-apply` is all or nothing**: all its assignments are written in one transaction.
5. **No command removes or changes a rule.** The ticket does not ask for one, and ADR 0005 says
   nothing is deleted, so a mistaken rule stays until a later ticket adds a way to retire it.
6. **Rule-suggest counts only lines a person gave.** A line a rule gave is not counted, even if
   the person agrees with it. If the person re-assigns it by hand (`line-assign` to the same owner),
   its reason becomes `hand` and it counts from then on.
