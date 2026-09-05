from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from .context import TokenEstimator
from .runtime import Orchestrator
from .state import StateEngine
from .storage import Storage


def advanced_demo(base: Path | None = None) -> dict:
    from .evaluation import Evaluator
    from .governance import PermissionPolicy
    from .indexing import MultiLanguageIndexer
    from .orchestration import AgentRole, MultiAgentPipeline, PersistentJobQueue, WorkerPool
    from .runtime import MockModel
    root = base or Path(tempfile.mkdtemp(prefix="context-agent-v3-"))
    root.mkdir(parents=True, exist_ok=True)
    sample = root / "Sample.java"; sample.write_text("class Sample { public void run() {} }")
    index = MultiLanguageIndexer().analyze(sample)
    queue = PersistentJobQueue(root / "jobs.db")
    job_id = queue.enqueue("TASK-001", {"request": "Implementar recurso"})
    roles = [AgentRole(name, MockModel(), name) for name in ("planner", "executor", "verifier", "memory_writer")]
    pipeline = MultiAgentPipeline(*roles)
    WorkerPool(queue, lambda payload: pipeline.run(payload["request"], {})).drain()
    PermissionPolicy().authorize("read_file")
    evaluations = Evaluator().suite({"job_completed": lambda: queue.get(job_id)["status"] == "completed", "symbols_found": lambda: len(index["symbols"]) > 0})
    result = {"root": str(root), "index_engine": index["engine"], "symbols": index["symbols"], "job": queue.get(job_id)["status"], "evaluations": evaluations}
    queue.close()
    return result


def demo(base: Path | None = None) -> dict:
    root = base or Path(tempfile.mkdtemp(prefix="context-agent-"))
    storage = Storage(root / "data/agent.db", root / "data/events.jsonl")
    state = StateEngine(storage)
    decision = state.create("decision", "Usar SQLite", "Persistência local simples e verificável", tags=["storage"])
    file_ref = state.create("file", "agent/context.py", "Context Compiler", metadata={"path": "agent/context.py"})
    task = state.create("task", "Compilar contexto mínimo", "Selecionar somente memórias relevantes", scope="agent/context", relations=[decision.id, file_ref.id])
    state.create("fact", "Sem banco vetorial na V1", scope="architecture")
    state.create("bug", "Orçamento pequeno pode omitir fatos", scope="agent/context", relations=[task.id])
    runtime = Orchestrator(storage, Path.cwd())
    result = runtime.run("Implemente a compilação de contexto", task.id, "Economizar tokens", 900)
    state.complete_task(task.id)
    checkpoint = state.checkpoint("Economizar tokens", task.id, "Adicionar provedor real configurável")
    raw = TokenEstimator().estimate([x.to_dict() for x in storage.list()])
    used = result["result"]["context"]["token_estimate"]
    output = {"root": str(root), "raw_tokens": raw, "compiled_tokens": used, "saved_percent": round((1 - used / raw) * 100, 1), "handoff": state.handoff(checkpoint.id), "result": result["result"]["response"]}
    storage.close()
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agent")
    parser.add_argument("command", choices=["demo", "demo-advanced", "init", "state", "rebuild", "verify", "analyze", "serve", "shell", "create", "complete"])
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--path")
    parser.add_argument("--kind", choices=["task", "decision", "bug", "fact", "file", "checkpoint"])
    parser.add_argument("--title")
    parser.add_argument("--body", default="")
    parser.add_argument("--id")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args(argv)
    if args.command == "demo":
        print(json.dumps(demo(args.workspace), indent=2, ensure_ascii=False))
        return 0
    if args.command == "demo-advanced":
        print(json.dumps(advanced_demo(args.workspace), indent=2, ensure_ascii=False))
        return 0
    root = (args.workspace or Path.cwd()).resolve()
    data = root / ".ai-agent"
    storage = Storage(data / "agent.db", data / "events.jsonl")
    if args.command == "init":
        state = StateEngine(storage)
        task = state.create("task", "Definir primeira tarefa", status="open") if not storage.list("task") else storage.list("task")[-1]
        print(json.dumps({"workspace": str(root), "task": task.to_dict()}, indent=2, ensure_ascii=False))
    elif args.command == "state":
        print(json.dumps([entity.to_dict() for entity in storage.list()], indent=2, ensure_ascii=False))
    elif args.command == "rebuild":
        print(json.dumps({"rebuilt_entities": storage.rebuild_database()}))
    elif args.command == "verify":
        from .verifier import DeterministicVerifier
        result = DeterministicVerifier(root).run(["python", "-m", "unittest", "discover", "-s", "tests", "-v"])
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    elif args.command == "analyze":
        from .analyzer import PythonAnalyzer
        if not args.path:
            parser.error("analyze exige --path")
        print(json.dumps(PythonAnalyzer().analyze(root / args.path), indent=2, ensure_ascii=False))
    elif args.command == "create":
        if not args.kind or not args.title:
            parser.error("create exige --kind e --title")
        print(json.dumps(StateEngine(storage).create(args.kind, args.title, args.body).to_dict(), indent=2, ensure_ascii=False))
    elif args.command == "complete":
        if not args.id:
            parser.error("complete exige --id")
        print(json.dumps(StateEngine(storage).complete_task(args.id).to_dict(), indent=2, ensure_ascii=False))
    elif args.command == "shell":
        from .dashboard import repl
        repl(storage, root)
        storage.close()
        return 0
    elif args.command == "serve":
        from .dashboard import serve
        print(f"Terminal: http://127.0.0.1:{args.port}")
        serve(storage, port=args.port, workspace=root)
    storage.close()
    return 0
