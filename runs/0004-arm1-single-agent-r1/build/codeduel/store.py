"""In-memory storage that is safe to use from many threads."""

import threading
import uuid
from contextlib import contextmanager


class NotFound(KeyError):
    pass


class Store:
    def __init__(self, missing_message):
        self._items = {}
        self._lock = threading.Lock()
        self._missing_message = missing_message

    def add(self, item):
        """Keep the item and return its new id."""
        item_id = uuid.uuid4().hex
        with self._lock:
            self._items[item_id] = item
        return item_id

    @contextmanager
    def open(self, item_id):
        """Give exclusive access to an item for the length of the block."""
        with self._lock:
            if item_id not in self._items:
                raise NotFound(self._missing_message)
            yield self._items[item_id]

    @contextmanager
    def all(self):
        """Give exclusive access to every (id, item), oldest first."""
        with self._lock:
            yield self._items.items()
