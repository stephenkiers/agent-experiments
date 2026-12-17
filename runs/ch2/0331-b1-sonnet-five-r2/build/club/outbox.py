"""The default mail sender: one JSON file per email in DATA_DIR/outbox/."""
import json
import os


def send(message, data_dir=None):
    """Write the message. Sending the same message["id"] again replaces the file."""
    folder = os.path.join(data_dir or os.environ["DATA_DIR"], "outbox")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, message["id"] + ".json")
    # Written aside and renamed, so a reader never sees half a file.
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(message, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".tmp", path)
