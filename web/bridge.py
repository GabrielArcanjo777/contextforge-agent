"""Liga a página da demo ao pacote agent/. Roda dentro do Pyodide.

Nenhum número é calculado no JavaScript: tudo o que a página mostra sai daqui.
"""
from __future__ import annotations

import json
from pathlib import Path

from agent.cli import DEMO_BUDGET, seed_demo
from agent.context import TokenEstimator
from agent.dashboard import TerminalSession
from agent.models import Entity
from agent.state import StateEngine
from agent.storage import Storage

KINDS = {"task": "tarefa", "decision": "decisão", "file": "arquivo", "fact": "fato", "bug": "bug", "checkpoint": "checkpoint"}


class Demo:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        data = self.root / ".ai-agent"
        self.storage = Storage(data / "agent.db", data / "events.jsonl")
        self.state = StateEngine(self.storage)
        self.task_id = seed_demo(self.state)
        self.session = TerminalSession(self.storage, self.root)
        self.session.max_context_tokens = DEMO_BUDGET
        self.estimate = TokenEstimator().estimate

    def overview(self) -> str:
        return self._json(self._saved())

    def remember(self, name: str, text: str) -> str:
        try:
            self.state.remember(name.strip(), text.strip())
        except ValueError:
            return self._json(self._saved(), error="Escreva um nome com letras ou números.")
        return self._json(self._saved())

    def ask(self, text: str) -> str:
        # o que o compilador tinha para escolher, medido antes de a pergunta criar um checkpoint
        saved = self._saved()
        result = self.session.execute(text)
        if "error" in result:
            return self._json(saved, error=result["error"])
        if "context" in result:
            return self._json(saved, output=result["output"], route="model", context=result["context"], task_id=result["task_id"])
        return self._json(self._saved(), output=result["output"], route=result.get("route", "command"))

    def _saved(self) -> list[Entity]:
        return [entity for entity in self.storage.list() if entity.status != "archived"]

    def _json(self, saved: list[Entity], context: dict | None = None, task_id: str | None = None, **extra) -> str:
        raw = self.estimate([entity.to_dict() for entity in saved])
        used = context["token_estimate"] if context else 0
        order = self._order(context, task_id) if context else sorted(entity.id for entity in saved)
        saved = sorted(saved, key=lambda entity: order.index(entity.id) if entity.id in order else len(order))
        items = [self._item(entity, context, task_id or self.task_id) for entity in saved]
        return json.dumps({
            "items": items, "raw_tokens": raw, "used_tokens": used, "budget": DEMO_BUDGET,
            "saved_percent": round((1 - used / raw) * 100, 1), **extra,
        }, ensure_ascii=False)

    @staticmethod
    def _chosen(context: dict, task_id: str) -> list[str]:
        """IDs que foram para o modelo: tarefa atual primeiro, depois na ordem do pacote."""
        groups = ("relevant_facts", "relevant_decisions", "relevant_files", "relevant_bugs")
        chosen = [task_id, *(item["id"] for group in groups for item in context[group])]
        if context["previous_checkpoint"]:
            chosen.append(context["previous_checkpoint"]["id"])
        return chosen

    def _order(self, context: dict, task_id: str) -> list[str]:
        return self._chosen(context, task_id) + sorted(context["omitted_ids"])

    def _item(self, entity: Entity, context: dict | None, task_id: str) -> dict:
        used = bool(context) and entity.id in self._chosen(context, task_id)
        kind = "memória" if entity.id.startswith("MEM-") else KINDS[entity.kind]
        return {
            "id": entity.id, "kind": kind, "title": entity.title, "tokens": self.estimate(entity.to_dict()),
            "used": used, "reason": self._reason(entity, used, context, task_id) if context else "",
        }

    def _reason(self, entity: Entity, used: bool, context: dict, task_id: str) -> str:
        """Explica em uma frase a ordem de prioridade do ContextCompiler."""
        task = context["current_task"]
        if entity.id == task_id:
            return "é a tarefa atual"
        if not used:
            if entity.id in context["omitted_ids"]:
                return f"não coube no limite de {DEMO_BUDGET} tokens"
            return "é de outra tarefa" if entity.kind == "task" else "já existe um checkpoint mais novo"
        if entity.id.startswith("MEM-"):
            return "memórias guardadas entram primeiro"
        if entity.kind == "checkpoint":
            return "é o ponto em que o trabalho parou"
        if entity.id in task["relations"] or task_id in entity.relations:
            return "está ligado à tarefa atual"
        if entity.scope == task["scope"]:
            return "é do mesmo módulo da tarefa"
        return "sobrou espaço"
