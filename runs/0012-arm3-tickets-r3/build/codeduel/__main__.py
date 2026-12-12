"""Start the server on the port in the PORT environment variable."""
import os
import sys

from .api import Api
from .server import make_server
from .store import DuelStore, GameStore, PlayerStore


def main():
    text = os.environ.get("PORT", "")
    if not (text.isascii() and text.isdigit() and int(text) <= 65535):
        sys.exit("Set PORT to a number from 0 to 65535, "
                 "for example: PORT=8000 ./run.sh")
    try:
        server = make_server(int(text), Api(GameStore(), PlayerStore(),
                                          DuelStore()))
    except OSError as error:
        sys.exit("Could not start on port %s: %s" % (text, error))
    with server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
