"""Journal de l'expérience (SQLite) : expositions, puis vérité terrain en différé."""

from __future__ import annotations

import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS exposures (
    experiment TEXT NOT NULL, unit TEXT NOT NULL, variant TEXT NOT NULL,
    model_version TEXT NOT NULL, probability REAL NOT NULL, decision INTEGER NOT NULL,
    at TEXT NOT NULL, PRIMARY KEY (experiment, unit));
CREATE TABLE IF NOT EXISTS outcomes (
    experiment TEXT NOT NULL, unit TEXT NOT NULL, label INTEGER NOT NULL CHECK (label IN (0, 1)),
    at TEXT NOT NULL, PRIMARY KEY (experiment, unit));
"""


class Store:
    def __init__(self, path: Path | str):
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.executescript(SCHEMA)

    def variant_of(self, experiment: str, unit: str) -> str | None:
        with self._lock:
            row = self._db.execute(
                "SELECT variant FROM exposures WHERE experiment = ? AND unit = ?",
                (experiment, unit),
            ).fetchone()
        return row[0] if row else None

    def expose(self, experiment, unit, variant, model_version, probability, decision) -> bool:
        """Enregistre la PREMIÈRE exposition ; renvoie False si l'unité était déjà connue."""
        with self._lock, self._db:
            cursor = self._db.execute(
                "INSERT OR IGNORE INTO exposures VALUES (?, ?, ?, ?, ?, ?, ?)",
                (experiment, unit, variant, model_version, probability, decision, _now()),
            )
        return cursor.rowcount == 1

    def record_outcome(self, experiment: str, unit: str, label: int) -> tuple[str, int] | None:
        """Ajoute la vérité terrain. Renvoie (variante, décision) si elle est nouvelle.

        KeyError si l'unité n'a jamais été exposée ; None si l'étiquette était déjà connue.
        """
        with self._lock, self._db:
            row = self._db.execute(
                "SELECT variant, decision FROM exposures WHERE experiment = ? AND unit = ?",
                (experiment, unit),
            ).fetchone()
            if row is None:
                raise KeyError(unit)
            cursor = self._db.execute(
                "INSERT OR IGNORE INTO outcomes VALUES (?, ?, ?, ?)",
                (experiment, unit, label, _now()),
            )
        return (row[0], row[1]) if cursor.rowcount == 1 else None

    def exposed(self, experiment: str) -> list[tuple[str, int]]:
        """(variante, décision) de chaque unité déjà exposée."""
        with self._lock:
            return self._db.execute(
                "SELECT variant, decision FROM exposures WHERE experiment = ?", (experiment,)
            ).fetchall()

    def started(self, experiment: str) -> datetime | None:
        """Date de la première exposition de l'expérience (None si aucune)."""
        with self._lock:
            (first,) = self._db.execute(
                "SELECT MIN(at) FROM exposures WHERE experiment = ?", (experiment,)
            ).fetchone()
        return datetime.fromisoformat(first) if first else None

    def joined(self, experiment: str) -> list[tuple[str, int, int]]:
        """(variante, étiquette, décision) pour chaque unité dont la vérité est connue."""
        with self._lock:
            return self._db.execute(
                "SELECT e.variant, o.label, e.decision FROM exposures e "
                "JOIN outcomes o USING (experiment, unit) WHERE e.experiment = ? ORDER BY e.unit",
                (experiment,),
            ).fetchall()


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
