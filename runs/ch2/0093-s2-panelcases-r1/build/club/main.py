"""Start-up: environment, logging, the timer and the web server."""
import logging
import os
import signal
import sys
import threading
from pathlib import Path

from .app import App
from .errors import StartupError
from .web import Server

log = logging.getLogger("club")


def set_up_logging(data_dir):
    """Errors, starts and stops go to the screen and to ``DATA_DIR/server.log``."""
    Path(data_dir).mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(),
                  logging.FileHandler(Path(data_dir) / "server.log", encoding="utf-8")])


def main():
    data_dir = os.environ.get("DATA_DIR")
    port = os.environ.get("PORT", "")
    if not data_dir or not port.isdigit():
        print("Set PORT to a port number and DATA_DIR to a folder.", file=sys.stderr)
        return 2
    set_up_logging(data_dir)
    try:
        app = App(data_dir, os.environ.get("ORGANISER_EMAIL", ""),
                  os.environ.get("MAIL_SENDER", "outbox"))
        server = Server(("127.0.0.1", int(port)), app)
    except (StartupError, OSError, OverflowError) as error:
        log.error("Cannot start: %s", error)
        return 1

    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    threading.Thread(target=app.run_timer, daemon=True).start()
    log.info("Listening on 127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    except Exception:
        log.exception("The server stopped because of an error")
        return 1
    finally:
        app.stop()
        server.server_close()
        log.info("Stopped")
    return 0
