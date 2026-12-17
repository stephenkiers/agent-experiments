# R6 step 1 (retrospective): predictions, written 2026-12-15 before any data was read

1. Serious (critical + high) review findings per 100 changed lines are roughly flat for small and medium changes and rise for the largest quarter of changes.
2. Files touched or planned units predict serious findings per change better than diff lines do (higher rank correlation).
3. Fix rounds and check failures rise with size faster than linearly: the largest quarter of changes has more than twice the fix rounds of the smallest quarter.
4. The stored history will be too thin on owner minutes and post-merge fixes to say anything about them.
5. Fewer than 150 reviewed changes will have both a size measure and an outcome that can be joined.
