"""Wiring: the parts of the service, set up from the environment and DATA_DIR."""

import logging
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import Config
from .context import Ctx
from .errors import StartupError
from .jobs import Worker
from .mail import Mailer, write_missing_templates
from .members import create_first_organiser
from .people import is_valid_email, normalise_email
from .store import Store
from .timeutil import Clock

log = logging.getLogger("club")
LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"


class App:
    """Everything the server needs. Build one, call start(), then serve requests with it.

    base_dir holds server.py and the templates/ folder. data_dir holds everything
    the service saves. The environment supplies ORGANISER_EMAIL (first start only),
    optional ORGANISER_NAME, and optional MAIL_SENDER.
    """

    def __init__(self, base_dir, data_dir, env):
        self.base_dir = Path(base_dir)
        self.data_dir = Path(data_dir)
        self.env = env
        self.templates_dir = self.base_dir / "templates"
        self.clock = Clock(self.data_dir / "now.txt")
        self.config = Config(self.data_dir / "config.json")
        self.store = Store(self.data_dir)
        self.mailer = Mailer(self.data_dir, env.get("MAIL_SENDER") or None, self.config.current)
        self.worker = None

    def start(self):
        """Check the set-up and create what is missing. Raises StartupError or ConfigError with what to fix."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        _configure_logging(self.data_dir / "errors.log")
        self.config.ensure_file()
        self.config.load()
        self.mailer.check()
        write_missing_templates(self.templates_dir)
        with self.store.transaction() as state:
            if not state["initialised"]:
                email = (self.env.get("ORGANISER_EMAIL") or "").strip()
                if not email:
                    raise StartupError(
                        "ORGANISER_EMAIL must be set the first time the service starts, "
                        "to name the club's first organiser."
                    )
                email = normalise_email(email)
                if not is_valid_email(email):
                    raise StartupError(f"ORGANISER_EMAIL isn't a valid email address: {email!r}.")
                name = (self.env.get("ORGANISER_NAME") or "").strip() or "Club organiser"
                create_first_organiser(self.context(), state, email, name)
        self.worker = Worker(self)
        self.worker.start()

    def context(self):
        """The time now, the settings in use, and the club's timezone, for one request or pass."""
        settings = self.config.current()
        return Ctx(
            now=self.clock.now(),
            settings=settings,
            tz=ZoneInfo(settings["timezone"]),
            templates_dir=self.templates_dir,
        )


def _configure_logging(path):
    logger = logging.getLogger("club")
    logger.setLevel(logging.INFO)
    for handler in logger.handlers:
        if getattr(handler, "baseFilename", None) == str(path):
            return  # already logging here (e.g. a second App in the same process)
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setLevel(logging.WARNING)
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(handler)
