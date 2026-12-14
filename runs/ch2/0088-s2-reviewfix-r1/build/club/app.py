"""Start-up: checking the settings, the background threads and the HTTP server."""
from __future__ import annotations

import logging
import os
import sqlite3
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from . import (
    api,
    auth,
    bookings,
    config,
    fields,
    limits,
    logs,
    mail,
    members,
    notices,
    reminders,
    templates,
)
from .context import App, Work
from .errors import ClockError, SettingsError, TemplateError
from .models import MailKind, Recipient
from .senders import find_sender
from .storage import Store

PORT_MAX = 65535


@dataclass(frozen=True)
class Environment:
    port: int
    data_dir: Path
    organiser_email: str  # "" if not set
    mail_sender: str      # "" if not set


def read_environment(env: Mapping[str, str]) -> Environment:
    """Raises SettingsError naming the variable that is wrong."""
    port = env.get("PORT", "")
    if not (port.isascii() and port.isdigit() and 1 <= int(port) <= PORT_MAX):
        raise SettingsError(f"PORT must be a number from 1 to {PORT_MAX}, not {port!r}")
    data_dir = env.get("DATA_DIR", "")
    if not data_dir:
        raise SettingsError("DATA_DIR must name the folder to keep data in")
    organiser = env.get("ORGANISER_EMAIL", "")
    cleaned = fields.clean_email(organiser)
    if organiser and not fields.is_email(cleaned):
        raise SettingsError(f"ORGANISER_EMAIL is not an email address: {organiser!r}")
    sender = env.get("MAIL_SENDER", "")
    if sender:
        find_sender(sender)
    return Environment(int(port), Path(data_dir).resolve(), cleaned, sender)


def build(env: Environment) -> App:
    """Open the data and check everything needed to run.

    Raises SettingsError, TemplateError, ClockError, OSError or sqlite3.Error.
    """
    templates.check_all()
    env.data_dir.mkdir(parents=True, exist_ok=True)
    path = env.data_dir / "config.json"
    config.write_default(path)
    app = App(env.data_dir, Store(env.data_dir / "club.db"), config.ConfigSource(path),
              env.mail_sender, env.organiser_email)
    with app.work() as work:
        if env.organiser_email:
            members.ensure_first_organiser(work, env.organiser_email)
        if not work.db.organisers():
            raise SettingsError("set ORGANISER_EMAIL to the first organiser's address")
    return app


def do_timed_work(work: Work) -> None:
    """Everything that happens because of the time or the settings, not a request."""
    for trip in work.db.open_trips(work.now):
        bookings.promote_waiting(work, trip)  # e.g. the late window was shortened
        reminders.send_due(work, trip)
    auth.tidy(work)


def report_settings_problem(work: Work, already_told: str | None) -> str | None:
    """Email the organisers about a new mistake in config.json. Returns the mistake."""
    problem = work.app.settings.problem
    if problem and problem != already_told:
        for member in work.db.organisers():
            notices.send(work, MailKind.CONFIG_PROBLEM, Recipient.of(member),
                         {"problem": problem})
    return problem


def run_timed_work(app: App) -> None:
    told: str | None = None
    while True:
        try:
            with app.work() as work:
                do_timed_work(work)
                problem = report_settings_problem(work, told)
            told = problem
        except (sqlite3.Error, OSError, ClockError):
            logging.exception("timed work could not run; will try again")
        time.sleep(limits.TICK_SECONDS)


class Server(ThreadingHTTPServer):
    """One thread per request, up to a limit; further connections wait their turn."""

    daemon_threads = True
    request_queue_size = limits.REQUEST_BACKLOG

    def __init__(self, address: tuple[str, int],
                 handler: type[BaseHTTPRequestHandler]) -> None:
        self._slots = threading.BoundedSemaphore(limits.REQUEST_THREADS_MAX)
        super().__init__(address, handler)

    def process_request(self, request: Any, client_address: Any) -> None:
        self._slots.acquire()
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._slots.release()
            raise

    def process_request_thread(self, request: Any, client_address: Any) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


def _die(failure: threading.ExceptHookArgs) -> None:
    """A background thread met a bug: stop, rather than run on without reminders or mail."""
    logging.critical("a background thread failed; stopping", exc_info=(
        failure.exc_type, failure.exc_value or failure.exc_type(), failure.exc_traceback))
    os._exit(1)


def main() -> None:
    logs.set_up()
    try:
        env = read_environment(os.environ)
        app = build(env)
        mailer = mail.Mailer(app)
        server = Server(("127.0.0.1", env.port), api.make_handler(app, mailer))
    except (SettingsError, TemplateError, ClockError, OSError, sqlite3.Error) as error:
        raise SystemExit(f"Cannot start: {error}") from error
    threading.excepthook = _die
    mailer.start()
    threading.Thread(target=run_timed_work, args=(app,), daemon=True, name="timer").start()
    logging.info("listening on 127.0.0.1:%s, data in %s", env.port, env.data_dir)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
