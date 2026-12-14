"""Counts repeated failures of background work so that they can be seen, not just printed."""
import logging
import threading
from dataclasses import asdict, dataclass
from typing import Dict, List

log = logging.getLogger(__name__)


@dataclass
class JobHealth:
    failures: int = 0      # since start-up
    failing: bool = False  # did the latest run fail?
    last_error: str = ""


class Health:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: Dict[str, JobHealth] = {}

    def succeeded(self, job: str) -> None:
        with self._lock:
            if job in self._jobs:
                self._jobs[job].failing = False

    def failed(self, job: str, error: BaseException) -> None:
        """Count a failure; log it unless it repeats the one before."""
        text = f"{type(error).__name__}: {error}"
        with self._lock:
            state = self._jobs.setdefault(job, JobHealth())
            repeat = state.failing and state.last_error == text
            state.failures, state.failing, state.last_error = state.failures + 1, True, text
        if not repeat:
            log.error("job=%s failed: %s", job, text)

    def failing(self) -> List[str]:
        with self._lock:
            return sorted(name for name, state in self._jobs.items() if state.failing)

    def report(self) -> Dict[str, Dict[str, object]]:
        with self._lock:
            return {name: asdict(state) for name, state in self._jobs.items()}
