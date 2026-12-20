"""Opening the club: read the settings, the templates and the saved records, or an import."""

from __future__ import annotations

import importlib
import os
import sys
import threading
import time
from pathlib import Path
from typing import Callable

from . import planning, splitting
from .access import AccessRecord
from .clock import Clock
from .costs import MoneyRules
from .membership import ensure_first_organiser
from .office import ClubOffice
from .post import Post, choose_delivery
from .records import ClubRecord
from .settings import StartupProblem, ensure_folder, read_club_settings, read_server_settings
from .storage import Storage, read_export
from .wording import Wording

TICKS_PER_SECOND = 4


def open_club(environ: dict[str, str], home: Path) -> tuple[ClubOffice, int]:
    server = read_server_settings(environ)
    ensure_folder(server.data_dir)
    settings = read_club_settings(server.data_dir)
    if os.getcwd() not in sys.path:
        sys.path.append(os.getcwd())  # so MAIL_SENDER can name a module beside the caller
    deliver = choose_delivery(server.data_dir, server.mail_sender)
    post = Post(Wording.read(home / "templates"), settings, server.organiser_email, deliver)
    rules = MoneyRules(
        split=_part(server.cost_splitter, "cost splitter", "split", splitting.split),
        plan=_part(server.settlement_planner, "settlement planner", "plan", planning.plan),
    )
    storage = Storage(server.data_dir)
    record, access = _records(storage, server.import_file)
    ensure_first_organiser(record, server.organiser_email)
    office = ClubOffice(record, access, settings, server, storage, post, Clock(server.data_dir), rules)
    office.save_now()
    return office, server.port


def _part(module_name: str | None, what: str, function: str, usual: Callable) -> Callable:
    """A swappable part: the named module's function, or the usual one if none is named."""
    if not module_name:
        return usual
    try:
        module = importlib.import_module(module_name)
    except Exception:
        raise StartupProblem(f"The {what} module {module_name} could not be loaded.")
    if not callable(getattr(module, function, None)):
        raise StartupProblem(f"The {what} module {module_name} has no {function} function.")
    return getattr(module, function)


def _records(storage: Storage, import_file: Path | None) -> tuple[ClubRecord, AccessRecord]:
    if storage.has_saved_state():
        return storage.load()
    if import_file is None:
        return ClubRecord(), AccessRecord()
    try:
        return read_export(import_file), AccessRecord()
    except StartupProblem:
        raise


def keep_time(office: ClubOffice) -> threading.Thread:
    """Watch the clock and do what falls due, without waiting for a request."""

    def watch() -> None:
        while True:
            try:
                office.tick()
            except Exception as problem:  # keep watching; the next tick tries again
                print(f"Timed work stopped for a moment: {problem}", file=sys.stderr)
            time.sleep(1 / TICKS_PER_SECOND)

    watcher = threading.Thread(target=watch, name="clock-watcher", daemon=True)
    watcher.start()
    return watcher
