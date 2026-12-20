"""Start the walking club service: PORT, DATA_DIR and ORGANISER_EMAIL come from the environment."""
import os
import signal
import sys

from club.app import App
from club.config import ConfigError
from club.http import Server, make_handler


def main():
    try:
        port = int(os.environ["PORT"])
        app = App(os.environ["DATA_DIR"], os.environ.get("ORGANISER_EMAIL", ""),
                  os.environ.get("IMPORT_FILE"))
    except KeyError as missing:
        sys.exit(f"Set the {missing.args[0]} environment variable.")
    except (ConfigError, ImportError, AttributeError, ValueError) as error:
        sys.exit(f"Cannot start: {error}")
    except Exception as error:
        sys.exit(f"Cannot start: {getattr(error, 'message', repr(error))}")
    try:
        server = Server(("127.0.0.1", port), make_handler(app))
    except (OSError, OverflowError) as error:
        sys.exit(f"Cannot listen on port {port}: {error}")
    signal.signal(signal.SIGTERM, lambda *args: sys.exit(0))
    app.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        app.close()


if __name__ == "__main__":
    main()
