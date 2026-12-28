# Questions, and what was decided

## T4: search and filters

1. **Is a `text` of only spaces "empty"?** No. Only `""` is refused; `" "` finds what holds a space.
2. **May `person` and `project` be given together?** Yes. Every filter given must pass, each on its
   own, so the two shares may be on different lines.
3. **Which letters are "the same" apart from capital and small?** Those of every language (`Ö` and
   `ö`, `Σ`, `σ` and `ς`; `ß` also matches `ss`). Accents still count, and text is not
   Unicode-normalised.
4. **Is `null` the same as leaving a field out?** No. It is a wrong type: `invalid_input`.
5. **What about `from` after `to`, or `min_total` above `max_total`?** Nothing is found; it is not
   an error. The same for a `currency` that nothing was bought in.
