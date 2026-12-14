"""Entry point: `python3 server.py`. Configuration comes from the environment."""

import logging
import os
import sys

from club.app import create_server


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    missing = [name for name in ("PORT", "DATA_DIR", "ORGANISER_EMAIL") if not os.environ.get(name)]
    if missing:
        sys.exit(f"Set these environment variables: {', '.join(missing)}")

    # Everything we write holds personal data or login links.
    os.umask(0o077)
    try:
        server = create_server(
            port=int(os.environ["PORT"]),
            data_dir=os.environ["DATA_DIR"],
            organiser_email=os.environ["ORGANISER_EMAIL"],
        )
    except (ValueError, OSError) as error:
        sys.exit(f"Cannot start: {error}")

    logging.info("Listening on http://127.0.0.1:%s", server.server_port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
