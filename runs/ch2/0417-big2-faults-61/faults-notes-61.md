# Notes on the faults for tickets 61 to 66

26 checks, 26 faults. No check was found too weak to trip, or to be testing the wrong thing.

- **How they were verified.** `prove.py` could not be used: the sandbox refuses to bind a local port
  (`PermissionError` in `free_port`). Do not trust `prove.py` where that happens: it counts "check broke" as a
  check that failed, so every fault looks proved. Instead the same checks were run, with `prove.py`'s own
  `apply`, against each build's real request handler over pipes instead of a port, and without the inner
  `sandbox-exec` box. All 26 checks pass on the unchanged tree and each fails on its own message with its fault
  in. A run of `prove.py` where servers can start is still to be done.
- **T63c** is `until=87`: its fault has `"at": 86` and was written and run against `kit/big2/trees/86`, so
  `prove.py` needs `--trees kit/big2/trees`.
- **T63s** covers food and the deposit due; the fault breaks the deposit due only. The food half of the check has
  no fault of its own.
- **T64r**: the fault is in the code that all mail to contacts shares, so with no contact left other older kinds
  (`trip_sheet`, `no_bed` and so on) go to nobody either. `over_budget` still goes to the club contact.
