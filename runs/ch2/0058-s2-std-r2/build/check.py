"""The one check to pass before shipping: lint, type check and tests."""

import subprocess
import sys

_STEPS = (
    ("lint", [sys.executable, "-m", "ruff", "check", "."]),
    ("type check", [sys.executable, "-m", "mypy"]),
    ("tests", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."]),
)


def main() -> int:
    """Run every step. Returns 1 if any fails, including a tool that is not installed."""
    failed = []
    for name, command in _STEPS:
        print(f"== {name}", flush=True)
        if subprocess.run(command, check=False, timeout=600).returncode != 0:
            failed.append(name)
    print(f"FAILED: {', '.join(failed)}" if failed else "all checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
