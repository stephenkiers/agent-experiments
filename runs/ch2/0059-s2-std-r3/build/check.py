"""The one check to run before shipping: lint, type check and tests.

``python3 check.py``. Needs the tools in requirements-dev.txt; a missing tool fails the
check.
"""

import subprocess
import sys

_STEPS = (
    ("lint", ("-m", "ruff", "check", ".")),
    ("type check", ("-m", "mypy")),
    ("tests", ("-m", "unittest", "discover", "-s", "tests", "-t", ".")),
)


def main() -> int:
    """Run every step, even after a failure. Returns 1 if any failed."""
    failed: list[str] = []
    for name, arguments in _STEPS:
        print(f"== {name}", flush=True)
        if subprocess.run((sys.executable, *arguments), check=False).returncode != 0:
            failed.append(name)
    print(f"FAILED: {', '.join(failed)}" if failed else "All checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
