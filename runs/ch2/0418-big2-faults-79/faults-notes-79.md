# Notes on the faults for tickets 79 to 84

- 28 checks, one fault each. None of them is written with `until=`, so none needs `at`.
- No check was found too weak to trip on its fault.
- How they were verified: this sandbox does not let a process bind a port, so `prove.py` could not start
  a server. The unchanged check functions were run instead against the service's own request handler
  inside one process, with its clock thread running. The unmodified service passed all 28, and each fault
  made its check fail with the message meant for it. A run of `prove.py` where servers can start is still
  to be done.
- A weakness in the runner: `prove.py` counts a check that broke (`check broke: PermissionError ...`) as a
  fault that tripped. Here it reported all 28 faults as good, though no server had started. Look at
  `results` in the `--json` output for `check broke` or `the server did not start` before trusting it.
