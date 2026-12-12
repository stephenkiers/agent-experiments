"""Start the server on the port given by the PORT environment variable."""

import os
import sys

from .server import Server
from .store import Stores


def main():
    try:
        port = int(os.environ["PORT"])
        if not 0 <= port <= 65535:
            raise ValueError
    except (KeyError, ValueError):
        sys.exit("Set PORT to a port number, for example: PORT=8000 ./run.sh")
    try:
        server = Server(("0.0.0.0", port), Stores())
    except OSError as problem:
        sys.exit(f"Could not listen on port {port}: {problem}")
    print(f"Code Duel is listening on port {port}", flush=True)
    with server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
