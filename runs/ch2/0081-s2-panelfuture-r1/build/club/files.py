import os
import tempfile
from pathlib import Path


def write_atomically(path, content, scratch_dir=None):
    """Write a whole file or nothing, so no reader ever sees half of it."""
    path = Path(path)
    handle, temporary = tempfile.mkstemp(dir=scratch_dir or path.parent, suffix=".tmp")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        out.write(content)
        out.flush()
        os.fsync(out.fileno())
    os.replace(temporary, path)
