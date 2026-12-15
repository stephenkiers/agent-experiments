"""Start-up: read the settings, check the files, and build the club.

Anything wrong here raises StartupError with a plain sentence, and the server exits.
"""

import json
import os
from dataclasses import dataclass

from .config import load_config
from .errors import StartupError
from .mailing import Templates, load_sender, outbox_sender
from .service import EMAIL_PATTERN, Club, email_key
from .storage import Store, check_document, new_state
from .timeutil import Clock

AUTH_MODES = ("link", "header")


@dataclass(frozen=True)
class Settings:
    port: int
    data_dir: str
    organiser_email: str | None
    auth_mode: str
    mail_sender: str | None
    import_file: str | None


def read_settings(env, base_dir):
    raw_port = env.get("PORT", "8000").strip()
    if not raw_port.isdigit() or not 0 < int(raw_port) < 65536:
        raise StartupError("PORT must be a port number from 1 to 65535.")

    auth_mode = env.get("AUTH", "link").strip() or "link"
    if auth_mode not in AUTH_MODES:
        raise StartupError("AUTH must be either link or header.")

    organiser = env.get("ORGANISER_EMAIL", "").strip() or None
    if organiser is not None and not EMAIL_PATTERN.match(organiser):
        raise StartupError("ORGANISER_EMAIL must be an email address.")

    return Settings(
        port=int(raw_port),
        data_dir=os.path.abspath(env.get("DATA_DIR") or os.path.join(base_dir, "data")),
        organiser_email=organiser,
        auth_mode=auth_mode,
        mail_sender=env.get("MAIL_SENDER", "").strip() or None,
        import_file=env.get("IMPORT_FILE", "").strip() or None,
    )


def _read_import(path):
    try:
        with open(path, encoding="utf-8") as handle:
            document = json.load(handle)
    except FileNotFoundError:
        raise StartupError(f"The import file {path} does not exist, so the server will not start.") from None
    except json.JSONDecodeError as error:
        raise StartupError(
            f"The import file {path} is not valid JSON (line {error.lineno}), so the server will not start."
        ) from None
    return check_document(document, f"The import file {path}")


def _ensure_organiser(state, address):
    """Create the named organiser if the club has no record of that address at all.

    An existing record is left alone, so an organiser who was switched off stays off.
    """
    key = email_key(address)
    if any(email_key(member["email"]) == key for member in state["members"]):
        return
    state["members"].append({
        "id": state["next_id"],
        "email": address,
        "name": address,
        "phone": "",
        "organiser": True,
        "active": True,
    })
    state["next_id"] += 1


def build_club(settings, base_dir):
    """Return (club, warnings). Raises StartupError if the server must not start."""
    try:
        os.makedirs(settings.data_dir, exist_ok=True)
    except OSError as error:
        raise StartupError(f"DATA_DIR {settings.data_dir} cannot be created: {error.strerror}.") from None

    config, warnings = load_config(settings.data_dir)
    templates = Templates.load(os.path.join(base_dir, "templates"))
    send = load_sender(settings.mail_sender) if settings.mail_sender else outbox_sender(settings.data_dir)
    store = Store(settings.data_dir)

    if store.exists():
        state = store.load()
        if settings.import_file:
            warnings.append(
                "IMPORT_FILE is ignored: DATA_DIR already holds club data, and it is not loaded over it."
            )
    elif settings.import_file:
        state = _read_import(settings.import_file)
        store.save(state)
    else:
        if settings.organiser_email is None:
            raise StartupError(
                "ORGANISER_EMAIL is not set, and DATA_DIR has no club data yet, "
                "so the first organiser cannot be created."
            )
        state = new_state()
        store.save(state)

    if settings.organiser_email:
        before = len(state["members"])
        _ensure_organiser(state, settings.organiser_email)
        if len(state["members"]) != before:
            store.save(state)

    club = Club(state, store, config, Clock(settings.data_dir), send, templates, settings.auth_mode)
    return club, warnings
