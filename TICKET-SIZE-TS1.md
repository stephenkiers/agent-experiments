# TS1: does one big ticket lose decisions that three smaller ones keep?

Spec: `queue/tests/050-TS1.md`. Harness: `harness/ch2/ticket_size.py` on the `ticket-size` branch.

## Predictions (copied unchanged from the spec, committed before the first run)

Written 2026-12-16, before any floor, ceiling or planned run. The answerer gate had been run once:
all four conditions failed it, on test lists that allowed too little. The lists were widened and the
recorded answers re-marked offline; the gate has not been run again.

1. All four answerer gates pass on the first run.
2. Every floor matches under 40% of its new-domain decisions.
3. Each single's ceiling matches at least 85%; the `all3` ceiling at least 75%.
4. Each single's planned mean closes at least 0.6 of its floor-to-ceiling gap.
5. `all3` planned mean is at least 5 of 40 below the three singles' planned means summed.
6. Most of that gap is in asking: `all3` surfaces fewer decisions than the singles summed, by at
   least half as many as it loses in matching.
7. No `all3` build stops at its session or cost limit.
8. Total spend is under $50.

## Results

Not run yet.
