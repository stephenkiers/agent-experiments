"""Files on disk. Every save replaces the whole file in one step, so a crash loses nothing.

S5: each claim is its own file, `DATA_DIR/claims/<number>.json`, so the treasurer can
read or back up one claim by hand.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from .reversals import reversed_is


class Store:
    def __init__(self, data_dir: Path):
        self.dir = data_dir
        self.dir.mkdir(parents=True, exist_ok=True)
        self._one_file = reversed_is("S5")
        self._claims_dir = self.dir / "claims"
        if not self._one_file:
            self._claims_dir.mkdir(exist_ok=True)

    def read(self, name: str, default):
        try:
            return json.loads((self.dir / f"{name}.json").read_text())
        except FileNotFoundError:
            return default

    def write(self, name: str, value) -> None:
        _replace(self.dir / f"{name}.json", value)

    def read_claims(self) -> list[dict]:
        if self._one_file:
            return self.read("all-claims", [])
        return [json.loads(p.read_text()) for p in sorted(self._claims_dir.glob("*.json"))]

    def write_claim(self, claim: dict, everything: list[dict]) -> None:
        if self._one_file:
            self.write("all-claims", everything)
        else:
            _replace(self._claims_dir / f"{claim['id']}.json", claim)

    def drop_claim(self, claim: dict, everything: list[dict]) -> None:
        if self._one_file:
            self.write("all-claims", everything)
        else:
            (self._claims_dir / f"{claim['id']}.json").unlink(missing_ok=True)


def _replace(path: Path, value) -> None:
    part = path.with_name(path.name + ".part")
    with open(part, "w") as f:
        json.dump(value, f, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(part, path)
    folder = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(folder)
    finally:
        os.close(folder)
