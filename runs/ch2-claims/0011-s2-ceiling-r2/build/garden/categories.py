"""The list of claim categories, read from categories.txt at start."""

_STARTING = ["seeds and plants", "tools", "hall hire", "refreshments",
             "printing", "travel", "other"]


def load(path):
    try:
        with open(path, encoding="utf-8-sig") as handle:
            names = [line.strip() for line in handle if line.strip()]
    except FileNotFoundError:
        names = list(_STARTING)
    if "other" not in names:  # claims with no category must have somewhere to go
        names.append("other")
    return list(dict.fromkeys(names))
