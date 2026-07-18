"""
Clipboard history storage for ClipFix.

SQLite-backed so history survives restarts.  The DB lives in the OS's
per-user data directory (works on both Linux and Windows).
"""

from __future__ import annotations

import os
import sqlite3
import sys
import time
from dataclasses import dataclass


def _data_dir() -> str:
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
    else:
        base = os.environ.get(
            "XDG_DATA_HOME", os.path.join(os.path.expanduser("~"), ".local", "share")
        )
    path = os.path.join(base, "ClipFix")
    os.makedirs(path, exist_ok=True)
    return path


@dataclass
class Item:
    id: int
    text: str
    source: str          # "clean" | "ocr" | "snip" | "manual"
    pinned: bool
    created_at: float

    @property
    def preview(self) -> str:
        first = " ".join(self.text.split())
        return first[:80] + ("…" if len(first) > 80 else "")

    @property
    def when(self) -> str:
        return time.strftime("%b %d, %H:%M", time.localtime(self.created_at))


class History:
    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or os.path.join(_data_dir(), "history.db")
        self._conn = sqlite3.connect(self.db_path)
        self._conn.execute(
            """CREATE TABLE IF NOT EXISTS items (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   text TEXT NOT NULL,
                   source TEXT NOT NULL DEFAULT 'clean',
                   pinned INTEGER NOT NULL DEFAULT 0,
                   created_at REAL NOT NULL
               )"""
        )
        self._conn.commit()

    # -- CRUD ---------------------------------------------------------------

    def add(self, text: str, source: str = "clean") -> Item:
        text = text.strip()
        # Avoid immediate duplicates: if identical to the newest item, bump it.
        row = self._conn.execute(
            "SELECT id, text FROM items ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        now = time.time()
        if row and row[1] == text:
            self._conn.execute("UPDATE items SET created_at=? WHERE id=?", (now, row[0]))
            self._conn.commit()
            return self.get(row[0])
        cur = self._conn.execute(
            "INSERT INTO items (text, source, pinned, created_at) VALUES (?,?,0,?)",
            (text, source, now),
        )
        self._conn.commit()
        return self.get(cur.lastrowid)

    def get(self, item_id: int) -> Item:
        r = self._conn.execute(
            "SELECT id, text, source, pinned, created_at FROM items WHERE id=?",
            (item_id,),
        ).fetchone()
        return Item(r[0], r[1], r[2], bool(r[3]), r[4])

    def all(self, query: str = "") -> list[Item]:
        sql = ("SELECT id, text, source, pinned, created_at FROM items "
               "WHERE text LIKE ? ORDER BY pinned DESC, created_at DESC LIMIT 500")
        rows = self._conn.execute(sql, (f"%{query}%",)).fetchall()
        return [Item(r[0], r[1], r[2], bool(r[3]), r[4]) for r in rows]

    def toggle_pin(self, item_id: int) -> None:
        self._conn.execute(
            "UPDATE items SET pinned = 1 - pinned WHERE id=?", (item_id,)
        )
        self._conn.commit()

    def delete(self, item_id: int) -> None:
        self._conn.execute("DELETE FROM items WHERE id=?", (item_id,))
        self._conn.commit()

    def clear_unpinned(self) -> None:
        self._conn.execute("DELETE FROM items WHERE pinned=0")
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()
