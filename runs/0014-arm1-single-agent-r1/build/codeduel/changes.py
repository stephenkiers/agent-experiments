"""A change one store has prepared, to be saved together with other stores' ones."""

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Change:
    writes: list  # (kind, key, data) records to add or replace
    deletes: list  # (kind, key) records to remove
    apply: Callable[[], None]  # updates memory; call only once saved
