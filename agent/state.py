from __future__ import annotations

import hashlib
import re
from typing import Any

from .models import Entity
from .storage import Storage


class StateEngine:
    def __init__(self, storage: Storage):
        self.storage = storage

    def create(self, kind: str, title: str, body: str = "", **kwargs: Any) -> Entity:
        entity = Entity(id=self.storage.next_id(kind), kind=kind, title=title, body=body, **kwargs)
        return self.storage.save(entity, f"{kind}_created")

    def update(self, entity_id: str, **changes: Any) -> Entity:
        entity = self.require(entity_id)
        for key, value in changes.items():
            if not hasattr(entity, key) or key in {"id", "kind", "created_at"}:
                raise ValueError(f"Campo inválido: {key}")
            setattr(entity, key, value)
        return self.storage.save(entity, f"{entity.kind}_updated")

    def complete_task(self, task_id: str) -> Entity:
        task = self.require(task_id, "task")
        task.status = "completed"
        return self.storage.save(task, "task_completed")

    def resolve_bug(self, bug_id: str) -> Entity:
        bug = self.require(bug_id, "bug")
        bug.status = "resolved"
        return self.storage.save(bug, "bug_resolved")

    def relate(self, source_id: str, target_id: str) -> Entity:
        source, _ = self.require(source_id), self.require(target_id)
        if target_id not in source.relations:
            source.relations.append(target_id)
        return self.storage.save(source, "relation_created")

    def checkpoint(self, goal: str, current_task: str, next_action: str) -> Entity:
        tasks = self.storage.list("task")
        bugs = self.storage.list("bug")
        metadata = {
            "goal": goal,
            "current_task": current_task,
            "open_tasks": [x.id for x in tasks if x.status != "completed"],
            "completed_tasks": [x.id for x in tasks if x.status == "completed"][-10:],
            "open_bugs": [x.id for x in bugs if x.status != "resolved"],
            "next_action": next_action,
        }
        return self.create("checkpoint", f"Checkpoint: {goal}", metadata=metadata, relations=[current_task])

    def handoff(self, checkpoint_id: str) -> str:
        checkpoint = self.require(checkpoint_id, "checkpoint")
        m = checkpoint.metadata
        return "\n".join([
            f"CURRENT: {m['current_task']}", f"GOAL: {m['goal']}",
            f"OPEN TASKS: {', '.join(m['open_tasks']) or '-'}",
            f"OPEN BUGS: {', '.join(m['open_bugs']) or '-'}",
            f"LAST CHECKPOINT: {checkpoint.id}", f"NEXT: {m['next_action']}",
        ])

    def remember(self, name: str, body: str, tags: list[str] | None = None, scope: str = "memory") -> Entity:
        """Memória nomeada reutilizável: upsert por nome (não duplica)."""
        slug, existing = self._find_memory(name)
        if existing:
            return self.update(slug, body=body, tags=tags or existing.tags, status="open")
        entity = Entity(id=slug, kind="fact", title=name, body=body, tags=tags or [], scope=scope)
        return self.storage.save(entity, "memory_saved")

    def recall(self, query: str = "") -> list[Entity]:
        """Memórias nomeadas (escopo memory), filtradas por texto."""
        memories = [e for e in self.storage.list("fact") if e.id.startswith("MEM-") and e.status != "archived"]
        if query:
            q = query.lower()
            memories = [e for e in memories if q in e.title.lower() or q in e.body.lower() or any(q in t.lower() for t in e.tags)]
        return memories

    def forget(self, name: str) -> bool:
        try:
            _, entity = self._find_memory(name)
        except ValueError:
            return False
        if not entity or entity.status == "archived":
            return False
        entity.status = "archived"
        self.storage.save(entity, "memory_archived")
        return True

    def _find_memory(self, name: str) -> tuple[str, Entity | None]:
        """ID e memória com esse nome. C++ e C# dão o mesmo ID; o segundo ganha um sufixo próprio."""
        def key(text: str) -> str:
            return re.sub(r"[\s_-]+", " ", text.lower()).strip()

        slug = self._memory_id(name)
        existing = self.storage.get(slug)
        if existing and key(existing.title) != key(name):
            slug += "-" + hashlib.sha256(key(name).encode()).hexdigest()[:8].upper()
            existing = self.storage.get(slug)
        return slug, existing

    @staticmethod
    def _memory_id(name: str) -> str:
        slug = "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-").upper()[:40]
        if not slug:
            raise ValueError("Nome de memória vazio")
        return "MEM-" + slug

    def require(self, entity_id: str, kind: str | None = None) -> Entity:
        entity = self.storage.get(entity_id)
        if not entity:
            raise KeyError(entity_id)
        if kind and entity.kind != kind:
            raise ValueError(f"{entity_id} não é {kind}")
        return entity

