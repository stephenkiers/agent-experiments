import os

from .server import create_server


def main():
    port = os.environ.get("PORT", "")
    if not port.isdigit():
        raise SystemExit("Set the PORT environment variable to a port number.")
    server = create_server(("0.0.0.0", int(port)))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
