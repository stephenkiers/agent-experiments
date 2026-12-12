import os
from pathlib import Path

from .server import create_server


def main():
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    data_dir = os.environ.get("DATA_DIR") or Path(__file__).resolve().parent.parent / "data"
    with create_server(host, port, data_dir) as server:
        print(f"Code Duel listening on http://{host}:{port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
