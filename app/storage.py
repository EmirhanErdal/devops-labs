"""Very small CSV-backed store for user records.

A CSV file keeps the example free of a database. It is fine for a single
process; with several Gunicorn workers or Kubernetes replicas each copy of the
file is independent (see the README for the trade-off).
"""

from __future__ import annotations

import csv
import threading
from pathlib import Path

FIELDS = ("name", "age", "city")


class UserStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._lock = threading.Lock()
        if not self.path.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._write([])

    def _read(self) -> list[dict]:
        with self.path.open(newline="", encoding="utf-8") as f:
            return [{"name": r["name"], "age": int(r["age"]), "city": r["city"]} for r in csv.DictReader(f)]

    def _write(self, rows: list[dict]) -> None:
        tmp = self.path.with_suffix(".tmp")
        with tmp.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        tmp.replace(self.path)

    def all(self) -> list[dict]:
        with self._lock:
            return self._read()

    def get(self, name: str) -> dict | None:
        return next((u for u in self.all() if u["name"] == name), None)

    def add(self, user: dict) -> bool:
        """Add a user; returns False if the name already exists."""
        with self._lock:
            rows = self._read()
            if any(u["name"] == user["name"] for u in rows):
                return False
            rows.append({k: user[k] for k in FIELDS})
            self._write(rows)
            return True

    def delete(self, name: str) -> bool:
        with self._lock:
            rows = self._read()
            kept = [u for u in rows if u["name"] != name]
            if len(kept) == len(rows):
                return False
            self._write(kept)
            return True

    def cities(self) -> list[str]:
        return sorted({u["city"] for u in self.all()})
