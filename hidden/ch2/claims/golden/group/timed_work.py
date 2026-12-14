"""Work that happens by the clock, with no request: the digest, nudges, waiting mail."""

from __future__ import annotations

import sys
import threading
import time


def start_timed_work(group, every: float = 0.25) -> threading.Thread:
    def loop() -> None:
        while True:
            try:
                with group.lock:
                    group.office.timed_work()   # reads the clock afresh each pass
            except Exception as problem:   # keep going: tomorrow's digest still matters
                print(f"timed work hit a problem: {problem!r}", file=sys.stderr)
            time.sleep(every)

    thread = threading.Thread(target=loop, daemon=True, name="timed-work")
    thread.start()
    return thread
