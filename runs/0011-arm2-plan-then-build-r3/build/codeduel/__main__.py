"""Start the server on the port in PORT."""

import os

from .server import Server
from .state import AppState


def main():
    port = int(os.environ.get("PORT") or 8000)
    with Server(("0.0.0.0", port), AppState()) as server:
        print(f"Code Duel is listening on port {port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
