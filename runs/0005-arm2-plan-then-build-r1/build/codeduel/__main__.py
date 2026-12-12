"""Start the server: PORT=8000 python3 -m codeduel"""

import os
import sys

from .api import Api
from .server import Server
from .store import GameStore


def main():
    port = os.environ.get("PORT", "")
    if not (port.isascii() and port.isdigit() and len(port) <= 5 and int(port) <= 65535):
        sys.exit("Set the PORT environment variable to a port number, e.g. PORT=8000 ./run.sh")
    host = os.environ.get("HOST", "0.0.0.0")
    with Server((host, int(port)), Api(GameStore())) as server:
        print(f"Code Duel listening on {host}:{server.server_port}", file=sys.stderr)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
