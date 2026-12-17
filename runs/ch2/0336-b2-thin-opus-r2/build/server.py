"""Start the walking club service.

Environment:
  PORT             port to listen on (127.0.0.1)
  DATA_DIR         folder for all saved data (created if missing)
  ORGANISER_EMAIL  the club's first organiser, created on first start
"""

import os
import sys
from http.server import ThreadingHTTPServer

from club.api import make_handler
from club.app import build_club, start_scheduler


def main():
    port = int(os.environ.get("PORT", "8000"))
    club = build_club(os.environ)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(club))
    server.daemon_threads = True
    stop = start_scheduler(club)
    print(f"walking club service listening on http://127.0.0.1:{port}",
          file=sys.stderr, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()


if __name__ == "__main__":
    main()
