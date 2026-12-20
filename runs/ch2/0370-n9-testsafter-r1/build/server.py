"""Start the trip service: PORT, DATA_DIR and ORGANISER_EMAIL come from the environment."""
import os
import sys

from club import checks, members
from club.app import App
from club.settings import SettingsError
from club.web import Server


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
    except (KeyError, ValueError):
        sys.exit("Set PORT (a number) and DATA_DIR before starting.")
    organiser = checks.clean_email(os.environ.get("ORGANISER_EMAIL", ""))
    try:
        app = App(data_dir, os.environ.get("MAIL_SENDER"))
    except (SettingsError, ImportError) as problem:
        sys.exit(f"Not starting: {problem}")
    with app.work() as ctx:
        if organiser:
            members.ensure_first_organiser(ctx, organiser)
        elif not ctx.one("SELECT 1 FROM members WHERE active = 1 AND organiser = 1"):
            sys.exit("Not starting: set ORGANISER_EMAIL to the first organiser's email address.")
    server = Server(port, app)  # bind first, so a second copy does no timed work
    app.start_background()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
