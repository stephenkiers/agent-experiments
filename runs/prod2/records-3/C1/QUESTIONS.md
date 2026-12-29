# Questions on C1: tax and tip

Each was open in the ticket. What was decided is how it is built now (ADR 0023).

1. **How is tax and tip divided?** In proportion to what each person, project and nobody has of the
   purchase's lines. Tax and tip are divided as one sum, so left over cents are placed once.
2. **Does a return give back some tax or tip?** No. A return takes off only its stated amount, and
   the division still goes by the lines as bought. After a full return, `totals` still counts the
   tax and tip. If a refund included them, lower them with `charge-set`.
3. **What if every line is zero but there is a tip?** It is unassigned.
4. **Do search bounds, `purchase-count` and the duplicate check use the new total?** Yes. So a
   purchase with a tip is not flagged against one with the same items and no tip. `charge-set` does
   not flag or unflag anything.
5. **`charge-set` with neither `tax` nor `tip`?** `invalid_input`.
6. **`charge-set` on an undone purchase?** `conflict`, as for assigning its lines.
7. **Do gift amounts (`gift-year`, `gift-person`) include tax and tip?** No. The ticket names only
   `totals`.
8. **Do receipt readers read tax or tip?** No. Neither layout has them; use `charge-set`.
