# Questions

Each has the decision taken while nobody could answer.

1. **How large may input be?** Amounts up to 999999999.99, quantities up to 1,000,000, 1,000 lines
   per purchase, 1,000 characters per text field, receipt files up to 1 MiB (ADR 0011).
2. **What code reports a database fault?** The contract lists none, so `internal_error` (ADR 0011).
3. **Is `"007.50"` a valid amount?** Yes: it is digits with two decimals. It prints as `"7.50"`.
4. **Is text trimmed?** No. It is stored as given; only all-blank text is refused. The receipt
   reader does trim lines and values.
5. **Are `"for": {}` and `"person": null` the same as leaving them out?** No, they are
   `invalid_input`, so a mistake cannot unassign a line.
6. **How strict is the receipt layout?** Lowercase headers in the order shown, then at least one
   item. The description starts after the first ` x ` and ends before the last ` = `.
7. **Node version.** TOOLBOX.md says Node 24, but the `node` on the path here is 22. The code was
   tested on 22 only.
