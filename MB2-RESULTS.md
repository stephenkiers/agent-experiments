# MB2: are more flaws hiding in the meals and budget checks?

Spec: `queue/tests/056-MB2.md`. Harness: `harness/ch2/ticket_size.py` on the `ticket-size` branch. Rerun of `MB1`, which stopped before any
model call.

**Status: running.** Cap $10.

## Predictions (copied unchanged from the spec)

Made 2026-12-17, before any `meals` or `budget` floor, ceiling, planned build or gate.

1. The `meals` and `budget` answerer gates both pass on their first run.
2. The post-hoc `all3` gate passes all three passes (0 failed of 99, three times).
3. Each floor matches under 40% of its domain's decisions.
4. Each ceiling matches at least 85%.
5. Each planned build closes at least 0.6 of its floor-to-ceiling gap.
6. At least one failed check in the `meals` or `budget` ceiling or planned builds is a `check flaw`.
7. No build breaks any of the 46 base checks.
8. Total spend is between $7.50 and $10, and nothing is dropped.

