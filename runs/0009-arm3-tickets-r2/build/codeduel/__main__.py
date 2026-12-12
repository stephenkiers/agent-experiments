"""Start the server on the port in the PORT environment variable."""

import os
import sys

from codeduel.app import App
from codeduel.server import create_server


def main():
    value = os.environ.get("PORT", "")
    try:
        port = int(value)
    except ValueError:
        port = -1
    if not 0 <= port <= 65535:
        sys.exit(f"PORT must be set to a port number, got {value!r}")
    with create_server(port, App(), host="0.0.0.0") as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
