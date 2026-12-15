"""Walking club trip service. Start with `python3 server.py`.

Environment: PORT, DATA_DIR, ORGANISER_EMAIL, and optionally MAIL_SENDER (see club/mailer.py).
"""

import logging
import os
import sys
import threading

from club import api, app
from club.config import ConfigError


def fail(message):
    sys.stderr.write("Cannot start: %s\n" % message)
    sys.exit(1)


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
        organiser_email = os.environ["ORGANISER_EMAIL"].strip()
    except (KeyError, ValueError) as exc:
        fail("PORT, DATA_DIR and ORGANISER_EMAIL must be set (%s)." % exc)
    os.makedirs(data_dir, exist_ok=True)
    logging.basicConfig(filename=os.path.join(data_dir, "server.log"), level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    try:
        ctx = app.build(data_dir, organiser_email, os.environ.get("MAIL_SENDER", "").strip())
    except (ConfigError, RuntimeError) as exc:
        logging.error("%s", exc)
        fail(str(exc))
    stop = threading.Event()
    api.run_scheduler(ctx, stop)
    server = api.serve(ctx, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()


if __name__ == "__main__":
    main()
