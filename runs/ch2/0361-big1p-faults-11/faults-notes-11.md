# Fault notes, tickets 11–20

Every check from T11a to T20c has a fault that trips it, worked out by tracing. The faults could
not be run here (see below).

## Weak spot (the check still trips)

- **T14c**: the `offered` branch only runs if the place that frees up is offered. With the default
  config (not in the late window), the first person waiting moves straight to `going`, so that
  branch never runs. A fault that only breaks the `offered` entry, such as leaving out its
  `position` or showing it as `waiting`, would not trip T14c. The fault used here breaks the
  `waiting` position, which counts from 0 instead of 1, so the check does trip.

## Running the prover

- `prove.py` calls `checks.load()` in `main()`, and then `checks.run()` calls `load()` again.
  The second load fails with `AssertionError: two checks named T01a` before any check runs.
- I got past this with a wrapper outside the kit that makes the second `load` do nothing. Even
  then, this sandbox does not allow binding to a local port, so every check stopped with
  `PermissionError` before reaching any request. As a result, none of the faults has been run.
