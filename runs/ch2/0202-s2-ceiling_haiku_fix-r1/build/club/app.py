"""Start-up: read the environment, check the settings, and build the club.

Environment (see CONTRACT.md and README.md):
    PORT              port to listen on, on 127.0.0.1 (default 8000)
    DATA_DIR          folder for everything the server saves (default ./data)
    ORGANISER_EMAIL   the club's first organiser (needed the first time)
    AUTH              'link' (default: emailed login links) or 'header' (X-Member-Email)
    MAIL_SENDER       importable module with send(message); default writes the outbox
    IMPORT_FILE       a file made by GET /export, loaded into an empty DATA_DIR
"""

import json
import os
import sys

from .clock import Clock
from .config import ConfigError, load_config
from .errors import ApiError
from .mail import Mailer, Templates, load_sender
from .service import Club, new_state, normalise_email, state_from_export
from .store import Store

AUTH_MODES = ("link", "header")
TEMPLATE_FOLDER = "templates"
DEFAULT_PORT = 8000


def build(environ, base_dir):
    """Return (club, port). Raises ConfigError, with a plain message, if the settings are wrong."""
    port = _port(environ.get("PORT"))
    auth_mode = environ.get("AUTH", "link")
    if auth_mode not in AUTH_MODES:
        raise ConfigError("The AUTH setting must be link or header.")
    data_dir = environ.get("DATA_DIR") or os.path.join(base_dir, "data")
    try:
        os.makedirs(data_dir, exist_ok=True)
    except OSError as error:
        raise ConfigError(f"DATA_DIR {data_dir} cannot be used: {error.strerror}.")

    config = load_config(os.path.join(data_dir, "config.json"))
    templates = Templates(os.path.join(base_dir, TEMPLATE_FOLDER))
    sender = load_sender(environ["MAIL_SENDER"]) if environ.get("MAIL_SENDER") else None
    mailer = Mailer(data_dir, templates, sender)
    store = Store(data_dir)
    state = _initial_state(store, environ.get("IMPORT_FILE"))
    club = Club(state, config, mailer, Clock(data_dir), store, auth_mode)

    organiser = environ.get("ORGANISER_EMAIL")
    if organiser:
        club.ensure_organiser(_organiser_address(organiser))
    elif not club.has_organiser():
        raise ConfigError("Set ORGANISER_EMAIL to the club's first organiser the first time the server starts.")
    return club, port


def _port(text):
    if text is None or text.strip() == "":
        return DEFAULT_PORT
    try:
        port = int(text)
    except ValueError:
        raise ConfigError("The PORT setting must be a number, such as 8000.")
    if not 0 < port < 65536:
        raise ConfigError("The PORT setting must be between 1 and 65535.")
    return port


def _organiser_address(text):
    try:
        return normalise_email(text)
    except ApiError:
        raise ConfigError("ORGANISER_EMAIL is not a valid email address.")


def _initial_state(store, import_file):
    """The saved state if there is one; otherwise the import file if one was named; otherwise an empty club."""
    if store.exists():
        if import_file:
            print("IMPORT_FILE is ignored, because DATA_DIR already holds a saved club.", file=sys.stderr)
        try:
            return store.load()
        except (OSError, ValueError) as error:
            raise ConfigError(f"The saved data in {store.path} cannot be read ({error}).")
    if import_file:
        return state_from_export(_read_import(import_file))
    return new_state()


def _read_import(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except json.JSONDecodeError as error:
        raise ConfigError(f"The import file {path} is not valid JSON (line {error.lineno}).")
    except UnicodeDecodeError:
        raise ConfigError(f"The import file {path} is not valid text.")
    except OSError as error:
        raise ConfigError(f"The import file {path} could not be read: {error.strerror}.")
