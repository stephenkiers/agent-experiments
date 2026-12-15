"""Startup: read the settings, check the club's files, and start the service.

Anything wrong at start is reported as one plain line on stderr, and the server exits non-zero.
"""

import os
import sys
import threading
import time
import traceback

from .clock import Clock
from .config import Config, load_settings
from .errors import ApiError, StartupError
from .mail import Templates, load_sender
from .service import Club
from .storage import Store, new_state, read_import
from .web import make_server

HOUSEKEEPING_SECONDS = 0.5


def build(env, root):
    """Check everything the server needs and return (club, settings, warnings)."""
    settings = load_settings(env, root)
    try:
        os.makedirs(settings.data_dir, exist_ok=True)
    except OSError as exc:
        raise StartupError(f"DATA_DIR {settings.data_dir} cannot be created ({exc.strerror}).") from exc

    config, warnings = Config.load(settings.data_dir)
    templates = Templates.load(os.path.join(root, "templates"))
    sender = load_sender(settings.mail_sender, os.path.join(settings.data_dir, "outbox"))

    store = Store(settings.data_dir)
    if store.exists():
        state = store.load()
        if settings.import_file:
            warnings.append("IMPORT_FILE is ignored because DATA_DIR already holds club data.")
    elif settings.import_file:
        state = read_import(settings.import_file)
    else:
        state = new_state()

    club = Club(config=config, state=state, store=store, clock=Clock(settings.data_dir),
                templates=templates, sender=sender, auth_mode=settings.auth_mode)
    if settings.organiser_email:
        club.ensure_organiser(settings.organiser_email)
    elif not club.has_organiser():
        raise StartupError("ORGANISER_EMAIL is not set, and the club has no organiser yet.")
    return club, settings, warnings


def _housekeeping_loop(club):
    last_problem = None
    while True:
        time.sleep(HOUSEKEEPING_SECONDS)
        try:
            club.housekeeping()
            last_problem = None
        except ApiError as exc:  # a broken clock file is reported once, not every half second
            if exc.message != last_problem:
                last_problem = exc.message
                print(f"Warning: {exc.message}", file=sys.stderr, flush=True)
        except Exception:
            traceback.print_exc()


def run(env, root):
    """Start the server. Returns the process exit status."""
    try:
        club, settings, warnings = build(env, root)
    except StartupError as exc:
        print(f"Cannot start: {exc}", file=sys.stderr, flush=True)
        return 1
    for warning in warnings:
        print(f"Warning: {warning}", file=sys.stderr, flush=True)

    try:
        server = make_server(club, settings.port)
    except OSError as exc:
        print(f"Cannot start: port {settings.port} is not available ({exc.strerror}).",
              file=sys.stderr, flush=True)
        return 1

    threading.Thread(target=_housekeeping_loop, args=(club,), daemon=True).start()
    print(f"Club server listening on 127.0.0.1:{settings.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
