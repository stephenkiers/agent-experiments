import json
import os


def write_json(path, value, scratch_dir):
    """Write a file in one step, so nobody ever reads half of it."""
    scratch = os.path.join(scratch_dir, f".writing-{os.path.basename(path)}")
    with open(scratch, "w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    os.replace(scratch, path)
