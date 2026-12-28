# 0015 A duplicate is found when a purchase is added

A new purchase is compared with those stored before it, in the transaction that stores it, and
purchases are added one at a time so that two copies entered at once cannot miss each other. The rule
lives in `src/core/duplicates.ts`: same merchant (trimmed, in lower case), date, currency and total
before returns. The match, its reason, and later what a person decided are kept in
`duplicate_cases`. A person's decision is final: a resolved case is not opened again. Migration 0003
applied the same rule once to the purchases that were already stored.

While a purchase is undone it is not compared with, and no case is open that it is part of: neither its
own, nor that of a purchase that looks like a copy of it. Such a case is kept and is open again when the
purchase is brought back. Undoing compares nothing anew.

A removed purchase is marked and kept. To every command but `duplicate-resolve` it and its lines do
not exist (`not_found`); to `duplicate-resolve` it is a case that is no longer open (`conflict`).
