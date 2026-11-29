"""SQLite store for form schemas (the cache and the form library).

Only blank-form structure lives here: labels, types, boxes. Never anything a user said. Sessions
are in memory and wiped, so no personal data is ever written to disk (milestone M5 enforces this).
"""

from __future__ import annotations

import asyncio
import sqlite3
import threading
import time
from collections.abc import Iterable
from pathlib import Path

from sunke.forms.schema import FormSchema

_SCHEMA = """
CREATE TABLE IF NOT EXISTS forms (
    id          TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    purpose     TEXT NOT NULL,
    language    TEXT NOT NULL,
    in_library  INTEGER NOT NULL DEFAULT 0,
    schema_json TEXT NOT NULL,
    created_at  REAL NOT NULL
)
"""


class FormStore:
    def __init__(self, path: Path | str = ":memory:") -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._db.execute(_SCHEMA)
            self._db.commit()

    # --- synchronous core (small, fast queries) -------------------------------------------

    def _get(self, form_id: str) -> FormSchema | None:
        with self._lock:
            row = self._db.execute(
                "SELECT schema_json FROM forms WHERE id = ?", (form_id,)
            ).fetchone()
        return FormSchema.model_validate_json(row[0]) if row else None

    def _put(self, schema: FormSchema, in_library: bool) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO forms (id, title, purpose, language, in_library, schema_json, "
                "created_at) VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET title=excluded.title, purpose=excluded.purpose, "
                "language=excluded.language, schema_json=excluded.schema_json, "
                "in_library=MAX(in_library, excluded.in_library)",
                (
                    schema.id,
                    schema.title,
                    schema.purpose,
                    schema.language,
                    int(in_library),
                    schema.model_dump_json(),
                    time.time(),
                ),
            )
            self._db.commit()

    def _library(self) -> list[FormSchema]:
        with self._lock:
            rows = self._db.execute(
                "SELECT schema_json FROM forms WHERE in_library = 1 ORDER BY title"
            ).fetchall()
        return [FormSchema.model_validate_json(r[0]) for r in rows]

    # --- async API ------------------------------------------------------------------------

    async def get(self, form_id: str) -> FormSchema | None:
        return await asyncio.to_thread(self._get, form_id)

    async def put(self, schema: FormSchema, *, in_library: bool = False) -> None:
        await asyncio.to_thread(self._put, schema, in_library)

    async def library(self) -> list[FormSchema]:
        return await asyncio.to_thread(self._library)

    async def seed(self, schemas: Iterable[FormSchema]) -> None:
        """Add forms to the library (idempotent)."""
        for schema in schemas:
            await self.put(schema, in_library=True)

    def close(self) -> None:
        with self._lock:
            self._db.close()


def load_schema_files(directory: Path) -> list[FormSchema]:
    """Read the checked-in `*.schema.json` library seeds."""
    return [
        FormSchema.model_validate_json(p.read_text(encoding="utf-8"))
        for p in sorted(directory.glob("*.schema.json"))
    ]
