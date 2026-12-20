"""Opening the club: read the settings, the templates and the saved records, or an import."""

from __future__ import annotations

import importlib
import os
import sys
import threading
import time
from pathlib import Path
from types import ModuleType

from . import payments, shares
from .access import AccessRecord
from .clock import Clock
from .costs import Costing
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
        sys.path.append(os.getcwd())  # so MAIL_SENDER, COST_SPLITTER and SETTLEMENT_PLANNER can name a module beside the caller
    deliver = choose_delivery(server.data_dir, server.mail_sender)
    post = Post(Wording.read(home / "templates"), settings, server.organiser_email, deliver)
    costing = Costing(
        split=_plugin(server.cost_splitter, shares, "split", "COST_SPLITTER"),
        plan=_plugin(server.settlement_planner, payments, "plan", "SETTLEMENT_PLANNER"),
    )
    storage = Storage(server.data_dir)
    record, access = _records(storage, server.import_file)
    ensure_first_organiser(record, server.organiser_email)
    office = ClubOffice(record, access, settings, server, storage, post, Clock(server.data_dir), costing)
    office.save_now()
    return office, server.port


def _plugin(module_name: str | None, default: ModuleType, function: str, setting: str):
    """The function a swappable part provides: from the named module, or the club's own."""
    module = default
    if module_name:
        try:
            module = importlib.import_module(module_name)
        except Exception:
            raise StartupProblem(f"The {setting} module {module_name} could not be loaded.")
    found = getattr(module, function, None)
    if not callable(found):
        raise StartupProblem(f"The {setting} module {module_name or 'built in'} has no {function} function.")
    return found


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
