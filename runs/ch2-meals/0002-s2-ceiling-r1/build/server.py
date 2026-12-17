"""Trip sign-up for a walking club. Start with `python3 server.py`; see club/ for how it works."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from club.settings import StartupProblem
from club.startup import keep_time, open_club
from club.web import make_server


def main() -> None:
    try:
        office, port = open_club(dict(os.environ), Path(__file__).resolve().parent)
        server = make_server(office, port)
    except StartupProblem as problem:
        print(str(problem), file=sys.stderr)
        sys.exit(2)
    except OSError as problem:
        print(f"The server could not start: {problem.strerror or problem}.", file=sys.stderr)
        sys.exit(2)
    keep_time(office)
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
