"""Start the service: PORT, DATA_DIR, ORGANISER_EMAIL
and optionally IMPORT_FILE come from the environment."""
import os
import signal
import sys
import threading

from club import members, transfer
from club.app import App
from club.common import Refused
from club.config import ConfigError
from club.web import Server


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
    except (KeyError, ValueError):
        sys.exit("Set PORT to a port number and DATA_DIR to a folder.")
    try:
        app = App(data_dir, os.environ.get("MAIL_SENDER"))
        if os.environ.get("IMPORT_FILE"):
            with app.work() as work:
                transfer.load(work, os.environ["IMPORT_FILE"])
        with app.work() as work:
            members.seed_first_organiser(work, os.environ.get("ORGANISER_EMAIL", ""))
    except transfer.ImportFailed as error:
        sys.exit(f"IMPORT_FILE could not be loaded, so nothing was imported: {error}")
    except ConfigError as error:
        sys.exit(str(error))
    except ImportError as error:
        sys.exit(f"MAIL_SENDER could not be loaded: {error}")
    except Refused:
        sys.exit("Set ORGANISER_EMAIL to the first organiser's email address.")

    server = Server(app, port)
    stop = threading.Event()
    threads = [threading.Thread(target=app.run_timer, args=(stop,), daemon=True)]
    if app.mailer.send:
        threads.append(threading.Thread(target=app.mailer.run, args=(stop,), daemon=True))
    for thread in threads:
        thread.start()

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    print(f"listening on 127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()


if __name__ == "__main__":
    main()
