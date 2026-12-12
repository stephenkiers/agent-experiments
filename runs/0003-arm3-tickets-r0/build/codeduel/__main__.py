"""Start the server on the port in the PORT environment variable."""

import os
import re
import sys

from .server import make_server


def main() -> None:
    text = os.environ.get("PORT", "")
    if not re.fullmatch(r"[0-9]{1,5}", text) or not 0 < int(text) <= 65535:
        sys.exit("Set PORT to a port number from 1 to 65535, "
                 "for example: PORT=8000 ./run.sh")
    try:
        with make_server(int(text)) as server:
            print(f"Code Duel is listening on port {text}", file=sys.stderr)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except OSError as exc:
        sys.exit(f"Could not start the server on port {text}: {exc}")


if __name__ == "__main__":
    main()
