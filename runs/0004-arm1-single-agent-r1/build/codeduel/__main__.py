import os

from .server import create_server


def main():
    host = os.environ.get("HOST", "0.0.0.0")  # reachable from other devices
    port = int(os.environ.get("PORT", "8000"))
    with create_server(host, port) as server:
        print(f"Code Duel is listening on http://{host}:{port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
