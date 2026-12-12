import os
import sys

from .server import create_server


def main():
    port = os.environ.get("PORT", "")
    if not (port.isascii() and port.isdigit() and int(port) <= 65535):
        sys.exit("Set the PORT environment variable to a port number, e.g. PORT=8000 ./run.sh")
    server = create_server("0.0.0.0", int(port))
    print(f"Code Duel is listening on port {server.server_address[1]}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


main()
