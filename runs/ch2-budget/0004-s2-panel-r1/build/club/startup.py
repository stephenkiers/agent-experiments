"""Opening the club: read the settings, the templates and the saved records, or an import."""

from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

from . import planning, splitting
from .access import AccessRecord
from .clock import Clock
from .membership import ensure_first_organiser
from .office import ClubOffice
from .parts import load_part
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
    storage = Storage(server.data_dir)
    record, access = _records(storage, server.import_file)
    ensure_first_organiser(record, server.organiser_email)
    splitter = (load_part(server.cost_splitter, "split", "cost splitter")
                if server.cost_splitter else splitting.split)
    planner = (load_part(server.settlement_planner, "plan", "settlement planner")
               if server.settlement_planner else planning.plan)
    office = ClubOffice(record, access, settings, server, storage, post, Clock(server.data_dir),
                        splitter, planner)
    office.save_now()
    return office, server.port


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
