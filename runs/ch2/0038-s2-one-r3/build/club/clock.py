"""The current time, and the one text format used to store and send times."""

from datetime import datetime, timezone


def parse(text):
    """Parse an ISO 8601 time. A time without an offset is taken to be UTC."""
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).replace(microsecond=0)


def fmt(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def now(data_dir):
    """DATA_DIR/now.txt if it exists (used by the tests), otherwise the real time."""
    try:
        text = (data_dir / "now.txt").read_text()
    except FileNotFoundError:
        return datetime.now(timezone.utc).replace(microsecond=0)
    # A half-written file raises here; better that than silently using real time.
    return parse(text)
