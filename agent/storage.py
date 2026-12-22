from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .models import Entity, now_iso


SCHEMA = """
CREATE TABLE IF NOT EXISTS counters(kind TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS entities(
 id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL,
 status TEXT NOT NULL, scope TEXT NOT NULL, origin TEXT NOT NULL,
 tags TEXT NOT NULL, relations TEXT NOT NULL, metadata TEXT NOT NULL,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_entities_kind_status ON entities(kind, status);
CREATE INDEX IF NOT EXISTS idx_entities_scope ON entities(scope);
CREATE TABLE IF NOT EXISTS cache(
 key TEXT PRIMARY KEY, result TEXT NOT NULL, dependencies TEXT NOT NULL,
 dependency_hashes TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS metrics(
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, value REAL NOT NULL,
 metadata TEXT NOT NULL, created_at TEXT NOT NULL
);
"""


class Storage:
    def __init__(self, db_path: str | Path, event_path: str | Path):
        self.db_path = Path(db_path)
        self.event_path = Path(event_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.event_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA)

    def close(self) -> None:
        self.connection.close()

    @contextmanager
    def _write(self) -> Iterator[None]:
        """Trava o banco já na leitura: outro processo espera, em vez de ler um valor que vai mudar."""
        with self.connection:
            if not self.connection.in_transaction:
                self.connection.execute("BEGIN IMMEDIATE")
            yield

    def next_id(self, kind: str) -> str:
        prefix = {"task":"TASK", "decision":"DEC", "bug":"BUG", "fact":"FACT", "file":"FILE", "checkpoint":"CHK"}[kind]
        with self._write():
            row = self.connection.execute("SELECT value FROM counters WHERE kind=?", (kind,)).fetchone()
            value = (row["value"] if row else 0) + 1
            self.connection.execute("INSERT INTO counters(kind,value) VALUES(?,?) ON CONFLICT(kind) DO UPDATE SET value=excluded.value", (kind, value))
        return f"{prefix}-{value:03d}"

    def save(self, entity: Entity, event_type: str = "entity_saved") -> Entity:
        entity.updated_at = now_iso()
        values = entity.to_dict()
        for key in ("tags", "relations", "metadata"):
            values[key] = json.dumps(values[key], ensure_ascii=False, sort_keys=True)
        columns = list(values)
        sql = f"INSERT INTO entities({','.join(columns)}) VALUES({','.join('?' for _ in columns)}) ON CONFLICT(id) DO UPDATE SET " + ",".join(f"{c}=excluded.{c}" for c in columns if c != "id")
        # o evento entra na mesma transação: se o log falhar, o banco volta atrás
        with self._write():
            self.connection.execute(sql, tuple(values[c] for c in columns))
            self.append_event(event_type, entity.id, entity.to_dict())
        return entity

    def get(self, entity_id: str) -> Entity | None:
        row = self.connection.execute("SELECT * FROM entities WHERE id=?", (entity_id,)).fetchone()
        return self._entity(row) if row else None

    def list(self, kind: str | None = None, status: str | None = None) -> list[Entity]:
        clauses, params = [], []
        if kind:
            clauses.append("kind=?"); params.append(kind)
        if status:
            clauses.append("status=?"); params.append(status)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        rows = self.connection.execute("SELECT * FROM entities" + where + " ORDER BY updated_at DESC", params).fetchall()
        return [self._entity(row) for row in rows]

    def append_event(self, event_type: str, entity_id: str | None, payload: dict[str, Any]) -> None:
        event = {"event": event_type, "entity_id": entity_id, "timestamp": now_iso(), "payload": payload}
        with self.event_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")

    def events(self) -> list[dict[str, Any]]:
        if not self.event_path.exists():
            return []
        # splitlines() também quebraria em U+2028 e U+0085, que podem estar dentro de um texto salvo
        return [json.loads(line) for line in self.event_path.read_text(encoding="utf-8").split("\n") if line]

    def reconstruct(self) -> dict[str, dict[str, Any]]:
        state: dict[str, dict[str, Any]] = {}
        for event in self.events():
            if event["entity_id"] and "kind" in event["payload"]:
                state[event["entity_id"]] = event["payload"]
        return state

    def rebuild_database(self) -> int:
        with self._write():
            state = self.reconstruct()
            if not state and self.list():
                raise ValueError("o log não tem nenhuma entidade; reconstruir apagaria o banco")
            self.connection.execute("DELETE FROM entities")
            self.connection.execute("DELETE FROM counters")
            for data in state.values():
                entity = Entity(**data)
                values = entity.to_dict()
                for key in ("tags", "relations", "metadata"):
                    values[key] = json.dumps(values[key], ensure_ascii=False, sort_keys=True)
                columns = list(values)
                self.connection.execute(f"INSERT INTO entities({','.join(columns)}) VALUES({','.join('?' for _ in columns)})", tuple(values[c] for c in columns))
            for kind, prefix in (("task", "TASK"), ("decision", "DEC"), ("bug", "BUG"), ("fact", "FACT"), ("file", "FILE"), ("checkpoint", "CHK")):
                maximum = max((int(entity_id.split("-")[1]) for entity_id in state if entity_id.startswith(prefix + "-")), default=0)
                self.connection.execute("INSERT INTO counters(kind,value) VALUES(?,?)", (kind, maximum))
        return len(state)

    def metrics(self) -> list[dict[str, Any]]:
        rows = self.connection.execute("SELECT * FROM metrics ORDER BY id").fetchall()
        return [{**dict(row), "metadata": json.loads(row["metadata"])} for row in rows]

    def metric(self, name: str, value: float, metadata: dict[str, Any] | None = None) -> None:
        with self.connection:
            self.connection.execute("INSERT INTO metrics(name,value,metadata,created_at) VALUES(?,?,?,?)", (name, value, json.dumps(metadata or {}), now_iso()))

    @staticmethod
    def _entity(row: sqlite3.Row) -> Entity:
        data = dict(row)
        for key in ("tags", "relations", "metadata"):
            data[key] = json.loads(data[key])
        return Entity(**data)
