"""Starts the expense-claims service: `python3 server.py`."""

from __future__ import annotations

import os
import sys

from group.startup import StartupProblem, open_group
from group.timed_work import start_timed_work
from group.web import make_server


def main() -> None:
    try:
        group = open_group(os.environ)
        server = make_server(group)
    except (StartupProblem, OSError) as problem:
        print(f"The claims service cannot start: {problem}")
        sys.exit(2)
    start_timed_work(group)
    server.serve_forever(poll_interval=0.2)


if __name__ == "__main__":
    main()
