from __future__ import annotations

import json

from .models import ContextPackage, Entity
from .storage import Storage


class TokenEstimator:
    def __init__(self, chars_per_token: float = 4.0):
        self.chars_per_token = chars_per_token

    def estimate(self, value: object) -> int:
        return max(1, int(len(json.dumps(value, ensure_ascii=False)) / self.chars_per_token))


class ContextCompiler:
    order = ("file", "decision", "bug", "fact", "checkpoint")
    fields = {"file": "relevant_files", "decision": "relevant_decisions", "fact": "relevant_facts", "bug": "relevant_bugs"}

    def __init__(self, storage: Storage, estimator: TokenEstimator | None = None):
        self.storage = storage
        self.estimator = estimator or TokenEstimator()

    def compile(self, task_id: str, goal: str, max_tokens: int = 2000, constraints: list[str] | None = None, max_memory_tokens: int | None = None, max_file_tokens: int | None = None) -> ContextPackage:
        task = self.storage.get(task_id)
        if not task or task.kind != "task":
            raise KeyError(task_id)
        package = ContextPackage(current_task=task.to_dict(), goal=goal, constraints=constraints or [])
        self._cut_task(package, max_tokens)
        budget = max_tokens - self.estimator.estimate(package.for_model())
        memory_budget = max_memory_tokens if max_memory_tokens is not None else budget
        file_budget = max_file_tokens if max_file_tokens is not None else budget
        checkpoint_seen = False
        for entity in self._candidates(task):
            # outras tarefas (e tipos sem campo no pacote) não entram no contexto da tarefa atual
            if entity.kind != "checkpoint" and entity.kind not in self.fields:
                continue
            # só o checkpoint mais recente disputa espaço; se ele não couber, um antigo
            # não entra no lugar, porque descreveria um estado que já mudou
            if entity.kind == "checkpoint":
                if checkpoint_seen:
                    continue
                checkpoint_seen = True
            value = entity.to_dict()
            # +2: separador na lista e arredondamento para baixo de cada estimativa;
            # sem isso a soma das partes fica menor que o pacote final e estoura o orçamento
            cost = self.estimator.estimate(value) + 2
            category_budget = file_budget if entity.kind == "file" else memory_budget
            if cost > budget or cost > category_budget:
                package.omitted_ids.append(entity.id)
                continue
            if entity.kind == "checkpoint":
                package.previous_checkpoint = value
            else:
                getattr(package, self.fields[entity.kind]).append(value)
            budget -= cost
            if entity.kind == "file":
                file_budget -= cost
            else:
                memory_budget -= cost
        package.token_estimate = self.estimator.estimate(package.for_model())
        self.storage.metric("context_tokens", package.token_estimate, {"task": task_id, "budget": max_tokens})
        return package

    def _cut_task(self, package: ContextPackage, max_tokens: int) -> None:
        """A tarefa atual sempre entra; se só ela já passa do orçamento, o texto dela é cortado."""
        def fits() -> bool:
            return self.estimator.estimate(package.for_model()) < max_tokens

        for name in ("body", "title"):
            if fits():
                return
            text, low, high = package.current_task[name], 0, len(package.current_task[name])
            while low < high:
                middle = (low + high + 1) // 2
                package.current_task[name] = text[:middle] + "…"
                low, high = (middle, high) if fits() else (low, middle - 1)
            package.current_task[name] = text[:low] + "…" if low else ""

    def _candidates(self, task: Entity) -> list[Entity]:
        from .memory_policy import MemoryPolicy
        policy = MemoryPolicy()
        hot = {task.id, *task.relations}
        entities = [x for x in self.storage.list() if x.id != task.id and x.status != "archived"]

        def score(entity: Entity) -> tuple[int, int, int, int, int]:
            relation = 0 if entity.id in task.relations or task.id in entity.relations else 1
            scope = 0 if entity.scope == task.scope else 1
            kind = self.order.index(entity.kind) if entity.kind in self.order else 99
            named_memory = 0 if entity.id.startswith("MEM-") else 1
            temperature = {"hot": 0, "warm": 1, "cold": 2}[policy.classify(entity, hot)]
            # ordem de prioridade: memória nomeada > ligada à tarefa > mesmo escopo > hot/warm/cold > tipo
            return (named_memory, relation, scope, temperature, kind)

        # empate: o mais recente primeiro (sort estável)
        entities.sort(key=lambda entity: entity.updated_at, reverse=True)
        return sorted(entities, key=score)
