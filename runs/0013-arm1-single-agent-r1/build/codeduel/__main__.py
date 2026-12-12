import os
import sys

from .server import make_server


def main():
    port = int(os.environ.get("PORT", "8000"))
    server = make_server("0.0.0.0", port)
    print(f"Code Duel listening on port {port}", file=sys.stderr, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
