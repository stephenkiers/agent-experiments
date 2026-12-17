"""Timed work: a background runner that fires due jobs without any request.

A job is saved in ``state["jobs"]`` under a key the caller chooses, e.g.
``"reminder:trip=4:member=9"``::

    jobs.schedule(state, key, at=<datetime>, kind="reminder", data={...})

Scheduling the same key again replaces the job, so moving a trip just
reschedules its reminders. ``jobs.cancel(state, key)`` removes one.

Features register a handler per kind with ``runner.handle(kind, fn)``. The
runner checks the clock (``now.txt`` included) twice a second; for each due job
it opens a transaction, removes the job and calls ``fn(state, job, now)`` with
the working data. The job's removal and everything the handler changes (mail
queued, flags set) are saved together, so a job is done exactly once even
across a crash, and jobs that fell due while the server was down fire as soon
as it starts again (client answer Q38). If the handler raises, the transaction
is discarded, the job stays, and it is retried a minute later.

``runner.every_tick(fn)`` registers ``fn(now)`` to be called on each pass, for
housekeeping such as retrying mail.
"""

import logging
import threading
import time

from . import clock

log = logging.getLogger(__name__)

TICK_SECONDS = 0.5
RETRY_FAILED_JOB_SECONDS = 60


def schedule(state, key, at, kind, data=None):
    state["jobs"][key] = {"key": key, "at": clock.to_iso(at), "kind": kind, "data": data or {}}


def cancel(state, key):
    state["jobs"].pop(key, None)


def cancel_prefix(state, prefix):
    """Cancel every job whose key starts with ``prefix``."""
    for key in [k for k in state["jobs"] if k.startswith(prefix)]:
        del state["jobs"][key]


class Runner:
    def __init__(self, store, clock_):
        self._store = store
        self._clock = clock_
        self._handlers = {}
        self._tick_functions = []
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread = None
        self._failed_until = {}  # job key -> monotonic time before which to skip it

    def handle(self, kind, fn):
        if kind in self._handlers:
            raise ValueError(f"a handler for job kind {kind!r} is already registered")
        self._handlers[kind] = fn

    def every_tick(self, fn):
        self._tick_functions.append(fn)

    def wake(self):
        """Run a pass now, e.g. after scheduling a job that is already due."""
        self._wake.set()

    def start(self):
        self._thread = threading.Thread(target=self._loop, name="job-runner", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def run_once(self):
        """One pass: fire every due job, then the tick functions."""
        now = self._clock.now()
        for key in self._due_keys(now):
            self._fire(key)
        for fn in self._tick_functions:
            try:
                fn(self._clock.now())
            except Exception:
                log.exception("background task %s failed", getattr(fn, "__qualname__", fn))

    def _loop(self):
        while not self._stop.is_set():
            try:
                self.run_once()
            except Exception:
                log.exception("job runner pass failed")
            self._wake.wait(TICK_SECONDS)
            self._wake.clear()

    def _due_keys(self, now):
        stamp = clock.to_iso(now)  # same fixed format, so text order is time order
        mono = time.monotonic()
        with self._store.read() as state:
            due = [
                (job["at"], key)
                for key, job in state["jobs"].items()
                if job["at"] <= stamp and self._failed_until.get(key, 0) <= mono
            ]
        return [key for _, key in sorted(due)]

    def _fire(self, key):
        try:
            with self._store.transaction() as state:
                job = state["jobs"].get(key)
                now = self._clock.now()
                if job is None or clock.parse_utc(job["at"]) > now:
                    return  # cancelled or moved meanwhile
                del state["jobs"][key]
                handler = self._handlers.get(job["kind"])
                if handler is None:
                    raise LookupError(f"no handler for job kind {job['kind']!r}")
                handler(state, job, now)
            self._failed_until.pop(key, None)
        except Exception:
            log.exception("job %s failed; will retry in %d seconds", key, RETRY_FAILED_JOB_SECONDS)
            self._failed_until[key] = time.monotonic() + RETRY_FAILED_JOB_SECONDS
