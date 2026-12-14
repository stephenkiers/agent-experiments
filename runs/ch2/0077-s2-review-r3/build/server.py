"""Entry point.

    python3 server.py                                  run the service
    python3 server.py recover-organiser EMAIL          make EMAIL an organiser
    python3 server.py recover-organiser EMAIL --revoke-others
    python3 server.py restore BACKUP_FILE              put a backup in place

All of these read DATA_DIR; running the service also needs PORT and, the first
time, ORGANISER_EMAIL. Stop the service before recovering or restoring.
"""
import fcntl
import logging
import os
import sys

from club import backups, members, web
from club.app import App


def lock(data_dir):
    """Stop two processes working on the same data. Held until the process ends."""
    os.makedirs(data_dir, exist_ok=True)
    handle = open(os.path.join(data_dir, "lock"), "w")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("The service is already running on this DATA_DIR. Stop it first.")
    return handle


def serve(data_dir):
    try:
        port = int(os.environ["PORT"])
    except (KeyError, ValueError):
        sys.exit("Set PORT to the number to listen on.")
    app = App(data_dir)
    with app.store.transaction() as db:
        members.apply_organiser_email(app.context(db), os.environ.get("ORGANISER_EMAIL", ""))
    server = web.Server(("127.0.0.1", port), app)
    app.start_background_work()
    logging.info("Listening on http://127.0.0.1:%d", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def recover(data_dir, address, revoke_others):
    app = App(data_dir)
    with app.store.transaction() as db:
        members.recover_organiser(app.context(db), address, revoke_others)
    print(f"{address} is now an organiser. Start the service and ask for a login link.")


def restore(data_dir, backup):
    from club.clock import Clock
    from club.context import Context
    from club.settings import Config

    clock, config = Clock(data_dir), Config(data_dir)
    aside = backups.restore(
        data_dir, backup, lambda db: Context(db, clock.now(), config.get())
    )
    print(f"Restored. The database that was there is in {aside}. Everyone must log in again.")


def main(arguments):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    data_dir = os.environ.get("DATA_DIR")
    if not data_dir:
        sys.exit("Set DATA_DIR to the folder for the club's data.")
    os.umask(0o077)  # the data folder holds phone numbers and login links
    command, *rest = arguments or ["serve"]
    handle = lock(data_dir)
    try:
        if command == "serve" and not rest:
            serve(data_dir)
        elif command == "recover-organiser" and rest and rest[1:] in ([], ["--revoke-others"]):
            recover(data_dir, rest[0], bool(rest[1:]))
        elif command == "restore" and len(rest) == 1:
            restore(data_dir, rest[0])
        else:
            sys.exit(__doc__)
    except ValueError as error:
        sys.exit(str(error))
    finally:
        handle.close()


if __name__ == "__main__":
    main(sys.argv[1:])
