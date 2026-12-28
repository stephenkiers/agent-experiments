# Open questions, and what was decided

1. **Is `"007.98"` an amount?** It is digits with two decimals, so it is accepted and printed as `"7.98"`.
2. **Is there a largest amount or quantity?** The ticket names none. An amount may have up to 18 digits
   before the point; a quantity goes up to 9007199254740991, the largest whole number JSON carries exactly.
   Beyond these is `invalid_input`.
3. **What about `null`, or `"for": {}`?** `for`, `person`, `project` and `quantity` may be left out, but
   `null` is a wrong type. `for` must name exactly one of the two. All these are `invalid_input`, as is
   `line-assign` with both. So `"person": null` does not unassign a line by accident.
4. **Which error comes first?** The whole input is checked before anything is looked up, so
   `invalid_input` wins over `not_found`.
5. **What if the database cannot be reached, or `migrate` was not run?** The contract has no code for
   this. The engine prints `internal_error`, exits 1 and puts the details on standard error.
6. **Are names trimmed, or unique?** Neither: they are stored as given, and two may be alike.
   In receipts, spaces around lines and values are dropped.
7. **Must receipt headers come in the order shown?** Yes: `merchant`, `date`, `currency`.
8. **A receipt path that is a directory or a device?** `not_found`: there is no such file. A file that
   cannot be opened, or is not UTF-8, is `invalid_input`. Relative paths start at the working directory.
9. **Node version.** `TOOLBOX.md` says Node 24, but `node` here is 22. The code avoids anything newer
   than 22.
