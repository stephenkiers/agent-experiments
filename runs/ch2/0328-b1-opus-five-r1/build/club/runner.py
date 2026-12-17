"""Timed work, done in the background without any request.

A background thread wakes every ``TICK_SECONDS`` (well inside the promised
2 seconds), reads the clock, and:

1. runs every timed job whose time has come, oldest first, and
2. runs each registered periodic task (mail retries, tidying up).

**Jobs** are stored in ``state["jobs"]``, so they survive restarts: anything
that fell due while the server was down runs on the first tick after start.
A job is removed in the same transaction as the work it does, so it happens
exactly once, even if the server is killed part-way.

Schedule one from inside any transaction:

    runner.schedule(state, "reminder", run_at, {"trip_id": 4}, key="reminder:4")

and register what it does at start-up:

    runner.on("reminder", send_reminder)   # send_reminder(state, payload, now)

The handler runs inside the job's transaction; it may queue mail and change
anything.  Using a ``key`` makes scheduling replace an earlier job with the
same key (for example when a trip's time moves), and ``cancel(state, key)``
removes it.  If a handler raises, the error is logged, the job is kept, and
it is tried again a minute later.
"""

import logging
import threading
import time

from .clock import format_utc, parse_utc
from .store import next_id

log = logging.getLogger(__name__)

TICK_SECONDS = 0.5
RETRY_FAILED_JOB_SECONDS = 60


def schedule(state, kind, run_at, payload=None, key=None):
    """Store a job to run at ``run_at`` (aware datetime).  Returns its key."""
    if key is None:
        key = f"job-{next_id(state, 'job')}"
    state["jobs"][key] = {"kind": kind, "run_at": format_utc(run_at), "payload": payload or {}}
    return key


def cancel(state, key):
    """Remove a job if it is still waiting.  Returns True if there was one."""
    return state["jobs"].pop(key, None) is not None


class Runner:
    def __init__(self, store, clock):
        self.store = store
        self.clock = clock
        self._handlers = {}
        self._periodic = []
        self._failed_until = {}  # job key -> monotonic time before which it is not retried
        self._stop = threading.Event()
        self._thread = None

    schedule = staticmethod(schedule)
    cancel = staticmethod(cancel)

    def on(self, kind, handler):
        """Register ``handler(state, payload, now)`` for jobs of ``kind``."""
        self._handlers[kind] = handler

    def every_tick(self, task):
        """Register ``task(now)`` to run on every tick, outside any transaction."""
        self._periodic.append(task)

    def start(self):
        self._thread = threading.Thread(target=self._loop, name="runner", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    def _loop(self):
        while not self._stop.is_set():
            started = time.monotonic()
            try:
                self.tick()
            except Exception:
                log.exception("Background work failed; will try again.")
            self._stop.wait(max(0.0, TICK_SECONDS - (time.monotonic() - started)))

    def tick(self):
        """Do everything that is due now.  Called by the thread; tests may call it directly."""
        now = self.clock.now()
        self._run_due_jobs(now)
        for task in self._periodic:
            try:
                task(now)
            except Exception:
                log.exception("Periodic task %s failed.", getattr(task, "__name__", task))

    def _run_due_jobs(self, now):
        with self.store.read() as state:
            due = sorted((parse_utc(job["run_at"]), key) for key, job in state["jobs"].items()
                         if parse_utc(job["run_at"]) <= now)
        for _, key in due:
            if self._failed_until.get(key, 0) > time.monotonic():
                continue
            try:
                with self.store.transaction() as state:
                    job = state["jobs"].pop(key, None)
                    if job is None:  # cancelled since we looked
                        continue
                    handler = self._handlers.get(job["kind"])
                    if handler is None:
                        raise LookupError(f"no handler for job kind {job['kind']!r}")
                    handler(state, job["payload"], now)
            except Exception:
                self._failed_until[key] = time.monotonic() + RETRY_FAILED_JOB_SECONDS
                log.exception("Timed job %s failed; it is kept and will be tried again.", key)
            else:
                self._failed_until.pop(key, None)
