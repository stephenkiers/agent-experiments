"""Keeping the saved data private, and to one process at a time."""

import fcntl
import logging
import os

log = logging.getLogger(__name__)


def make_private(directory):
    """Only the account running the service may read what is under here.

    Sets the umask for files made from now on, and fixes those already there.
    """
    os.umask(0o077)
    directory.mkdir(parents=True, exist_ok=True)
    for folder, _, names in os.walk(directory):
        for path, mode in [(folder, 0o700)] + [(os.path.join(folder, n), 0o600) for n in names]:
            try:
                if not os.path.islink(path):
                    os.chmod(path, mode)
            except FileNotFoundError:
                pass  # for example, delivered and deleted while we looked
            except PermissionError:
                log.warning("cannot restrict access to %s", path)


def lock(data_dir):
    """Claim DATA_DIR. Keep the returned file open for as long as it is in use."""
    handle = open(data_dir / "lock", "w")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        raise SystemExit(f"Another copy of the service is using {data_dir}; stop it first.")
    return handle
