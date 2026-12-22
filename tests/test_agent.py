import sys
import tempfile
import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from agent.context import ContextCompiler
from agent.analyzer import PythonAnalyzer
from agent.config import Settings
from agent.delta import DeltaWriter
from agent.costs import CostRouter, ModelOption
from agent.dashboard import HTML, QUESTION_TOKENS, THINK_TOKENS, TerminalSession, handler
from agent.evaluation import Evaluator
from agent.governance import PermissionPolicy, Redactor
from agent.indexing import MultiLanguageIndexer
from agent.integrations import OAuthPKCE, RestClient
from agent.memory_policy import MemoryPolicy
from agent.orchestration import AgentRole, MultiAgentPipeline, PersistentJobQueue, WorkerPool
from agent.retrieval import HashEmbedding, OptionalSemanticIndex
from agent.runtime import FileCache, MockModel, Orchestrator, RuleRouter
from agent.state import StateEngine
from agent.storage import Storage
from agent.tools import LocalTools
from agent.verifier import DeterministicVerifier
from agent.cli import advanced_demo, demo, seed_demo


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.storage = Storage(self.root / "agent.db", self.root / "events.jsonl")
        self.state = StateEngine(self.storage)

    def tearDown(self):
        self.storage.close()
        self.temp.cleanup()

    def test_entities_events_and_reconstruction(self):
        task = self.state.create("task", "Teste")
        self.state.complete_task(task.id)
        self.assertEqual(self.storage.get(task.id).status, "completed")
        self.assertEqual(self.storage.reconstruct()[task.id]["status"], "completed")
        self.assertEqual([x["event"] for x in self.storage.events()], ["task_created", "task_completed"])

    def test_relations_checkpoint_and_handoff(self):
        task = self.state.create("task", "Implementar", status="in_progress")
        decision = self.state.create("decision", "SQLite")
        self.state.relate(task.id, decision.id)
        checkpoint = self.state.checkpoint("Agente", task.id, "Testar")
        self.assertIn(decision.id, self.storage.get(task.id).relations)
        self.assertIn("NEXT: Testar", self.state.handoff(checkpoint.id))

    def test_context_budget_prioritizes_related(self):
        related = self.state.create("decision", "Relevante", "x" * 40)
        self.state.create("fact", "Irrelevante", "y" * 1000, scope="other")
        task = self.state.create("task", "Atual", relations=[related.id], scope="core")
        package = ContextCompiler(self.storage).compile(task.id, "Meta", max_tokens=350)
        self.assertEqual(package.relevant_decisions[0]["id"], related.id)
        self.assertLessEqual(package.token_estimate, 350)
        self.assertTrue(package.omitted_ids)

    def test_compiler_uses_only_latest_checkpoint(self):
        # Cada pergunta ao modelo cria um checkpoint; os antigos não podem gastar o orçamento.
        task = self.state.create("task", "Atual")
        fact = self.state.create("fact", "Fato", "z" * 400)
        for step in range(5):
            latest = self.state.checkpoint("Meta", task.id, f"passo {step}")
        package = ContextCompiler(self.storage).compile(task.id, "Meta", max_tokens=400)
        self.assertEqual(package.previous_checkpoint["id"], latest.id)
        self.assertIn(fact.id, [f["id"] for f in package.relevant_facts])

    def test_compiler_never_falls_back_to_old_checkpoint(self):
        # O mais novo não cabe: melhor nenhum do que um antigo, que descreve um estado que já mudou.
        task = self.state.create("task", "Atual")
        self.state.checkpoint("Meta", task.id, "curto")
        latest = self.state.checkpoint("Meta", task.id, "y" * 800)
        package = ContextCompiler(self.storage).compile(task.id, "Meta", max_tokens=300)
        self.assertIsNone(package.previous_checkpoint)
        self.assertEqual(package.omitted_ids, [latest.id])

    def test_compiler_never_exceeds_budget(self):
        task_id = seed_demo(self.state)
        for budget in range(300, 1000, 25):
            package = ContextCompiler(self.storage).compile(task_id, "Meta", max_tokens=budget)
            self.assertLessEqual(package.token_estimate, budget)
        # estado grande: a lista do que ficou de fora não pode entrar na conta nem ir para o modelo
        for index in range(300):
            self.state.create("fact", f"Fato solto {index}", scope="outro")
        package = ContextCompiler(self.storage).compile(task_id, "Meta", max_tokens=500)
        self.assertGreater(len(package.omitted_ids), 250)
        self.assertLessEqual(package.token_estimate, 500)
        self.assertNotIn("omitted_ids", package.for_model())

    def test_demo_keeps_task_related_and_drops_other_modules(self):
        result = demo(self.root / "demo")
        # mede o estado que o compilador tinha antes de rodar, não o que a execução criou depois
        self.assertLess(result["compiled_tokens"], result["raw_tokens"])
        self.assertLessEqual(result["compiled_tokens"], result["budget"])
        self.assertEqual(set(result["selected"]), {"FILE-001", "DEC-001", "FACT-001", "BUG-001"})
        self.assertEqual(set(result["omitted"]), {"FILE-002", "DEC-002", "DEC-003", "FACT-002"})

    def test_compiler_ignores_other_tasks(self):
        self.state.create("task", "Outra tarefa")
        fact = self.state.create("fact", "Banco", "SQLite")
        task = self.state.create("task", "Atual")
        package = ContextCompiler(self.storage).compile(task.id, "Meta")
        self.assertIn(fact.id, [f["id"] for f in package.relevant_facts])

    def test_router_and_orchestrator(self):
        task = self.state.create("task", "Executar")
        runtime = Orchestrator(self.storage, self.root, MockModel())
        self.assertEqual(RuleRouter().route("listar tarefas").target, "deterministic")
        self.assertEqual(runtime.run("Pense em uma solução", task.id, "Meta")["route"]["target"], "model")

    def test_router_matches_whole_words(self):
        router = RuleRouter()
        self.assertEqual(router.route("como digitar mais rápido?").target, "model")
        self.assertEqual(router.route("explique o estadonovo").target, "model")
        self.assertEqual(router.route("mostra o git log").target, "tool")

    def test_cache_invalidates_by_hash(self):
        path = self.root / "a.txt"
        path.write_text("a")
        tools = LocalTools(self.root)
        cache = FileCache(self.storage, tools)
        key = cache.put("consulta", "resultado", ["a.txt"])
        self.assertEqual(cache.get(key), "resultado")
        path.write_text("b")
        self.assertIsNone(cache.get(key))

    def test_rebuild_database_from_events(self):
        task = self.state.create("task", "Reconstruir")
        self.storage.connection.execute("DELETE FROM entities")
        self.assertIsNone(self.storage.get(task.id))
        self.assertGreaterEqual(self.storage.rebuild_database(), 1)
        self.assertEqual(self.storage.get(task.id).title, "Reconstruir")

    def test_delta_writer(self):
        writer = DeltaWriter(self.storage)
        writer.write(additions=["TASK-001"], next_action="Continuar")
        self.assertEqual(writer.since()[0]["payload"]["next"], "Continuar")

    def test_python_analyzer_and_verifier(self):
        source = self.root / "sample.py"
        source.write_text("import json\n\nclass A:\n    def run(self):\n        return 1\n")
        analysis = PythonAnalyzer().analyze(source)
        self.assertEqual([x["name"] for x in analysis["symbols"]], ["A", "run"])
        verified = DeterministicVerifier(self.root).run(["python", "-m", "py_compile", "sample.py"])
        self.assertTrue(verified.passed)

    def test_settings_validation(self):
        config = self.root / "config.json"
        config.write_text('{"max_context_tokens": 1000, "reserved_output_tokens": 100}')
        self.assertEqual(Settings.load(config).max_context_tokens, 1000)

    def test_multilanguage_indexer(self):
        java = self.root / "Book.java"
        java.write_text("class Book { public String title() { return \"x\"; } }")
        result = MultiLanguageIndexer().analyze(java)
        self.assertIn("Book", [symbol["name"] for symbol in result["symbols"]])

    def test_oauth_pkce_and_external_write_guard(self):
        pkce = OAuthPKCE.challenge()
        url = OAuthPKCE.authorization_url("https://example.test/auth", "client", "http://localhost/callback", ["repo"], pkce)
        self.assertIn("code_challenge_method=S256", url)
        with self.assertRaises(PermissionError):
            RestClient("https://example.test").request("POST", "/items", {})

    def test_cost_router_and_memory_policy(self):
        options = [ModelOption("cheap", {"text"}, 1, 2), ModelOption("strong", {"text", "coding"}, 5, 10, priority=1)]
        self.assertEqual(CostRouter().choose(options, "coding", 1000, 500, 1).name, "strong")
        task = self.state.create("task", "Hot", status="in_progress")
        self.assertEqual(MemoryPolicy().classify(task), "hot")

    def test_job_queue_idempotency_and_worker(self):
        queue = PersistentJobQueue(self.root / "queue.db")
        try:
            first = queue.enqueue("TASK-001", {"value": 2})
            second = queue.enqueue("TASK-001", {"value": 2})
            self.assertEqual(first, second)
            WorkerPool(queue, lambda payload: {"result": payload["value"] * 2}).drain()
            self.assertEqual(queue.get(first)["status"], "completed")
        finally:
            queue.close()

    def test_multiagent_pipeline(self):
        roles = [AgentRole(name, MockModel(), name) for name in ("planner", "executor", "verifier", "memory_writer")]
        output = MultiAgentPipeline(*roles).run("request", {})
        self.assertEqual(set(output), {"planner", "executor", "verifier", "memory_writer"})

    def test_optional_embeddings_governance_and_eval(self):
        index = OptionalSemanticIndex(HashEmbedding())
        index.add("A", "sqlite persistent memory")
        index.add("B", "banana recipe")
        self.assertEqual(index.search("sqlite memory")[0][0], "A")
        with self.assertRaises(PermissionError):
            PermissionPolicy().authorize("deploy")
        self.assertIn("[REDACTED]", Redactor().redact("api_key=secret-value"))
        self.assertTrue(Evaluator().run("ok", lambda: 1).passed)
        self.assertIn("ContextForge Terminal", HTML)

    def test_advanced_demo(self):
        result = advanced_demo(self.root / "advanced")
        self.assertEqual(result["job"], "completed")
        self.assertTrue(all(item["passed"] for item in result["evaluations"]))

    def test_secrets_guard_blocks_leak_and_passes_clean_repo(self):
        import subprocess
        repo = Path(__file__).resolve().parents[1]
        clean = subprocess.run([sys.executable, "scripts/check_secrets.py"], cwd=repo, capture_output=True, text=True)
        self.assertEqual(clean.returncode, 0, clean.stdout)
        leak = self.root / "leak.txt"
        leak.write_text("OPENROUTER_API_KEY=sk-or-v1-abcdefghijklmnopqrstuvwx12345678")
        subprocess.run(["git", "init", "-q"], cwd=self.root)
        subprocess.run(["git", "add", "leak.txt"], cwd=self.root)
        dirty = subprocess.run([sys.executable, str(repo / "scripts/check_secrets.py")], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(dirty.returncode, 1)
        self.assertIn("leak.txt", dirty.stdout)

    def test_named_memory_recall_and_forget(self):
        self.state.remember("Pref Gabriel", "Respostas curtas em PT-BR", tags=["user"])
        self.state.remember("Stack", "FastAPI + Next.js", tags=["tech"])
        recalled = self.state.recall("gabriel")
        self.assertEqual([e.id for e in recalled], ["MEM-PREF-GABRIEL"])
        self.assertEqual(len(self.state.recall()), 2)
        self.state.remember("Pref Gabriel", "Atualizado")
        self.assertEqual(self.storage.get("MEM-PREF-GABRIEL").body, "Atualizado")
        self.assertTrue(self.state.forget("Pref Gabriel"))
        self.assertEqual(self.storage.get("MEM-PREF-GABRIEL").status, "archived")
        self.assertEqual(len(self.state.recall()), 1)  # recall exclui arquivadas

    def test_compiler_prioritizes_named_memory_over_cold(self):
        from agent.memory_policy import MemoryPolicy
        task = self.state.create("task", "Atual", scope="core")
        self.state.remember("Contexto chave", "Fato essencial")
        self.assertEqual(MemoryPolicy().classify(self.storage.get("MEM-CONTEXTO-CHAVE"), {task.id}), "warm")  # recém-criada = warm; ponto é que MEM- entra mesmo sem relação com a task
        package = ContextCompiler(self.storage).compile(task.id, "Meta", max_tokens=500)
        memory_ids = [f["id"] for f in package.relevant_facts]
        self.assertIn("MEM-CONTEXTO-CHAVE", memory_ids)

    def test_compiler_priority_order(self):
        # memória nomeada > ligada à tarefa > mesmo escopo > temperatura; arquivada não entra
        for title, extra in (("frio", {}), ("quente", {"status": "blocked"}), ("escopo", {"scope": "core"}), ("ligado", {})):
            self.state.create("fact", title, "z" * 200, **extra)
        ids = {entity.title: entity.id for entity in self.storage.list()}
        old = "2020-01-01T00:00:00+00:00"
        self.storage.connection.execute("UPDATE entities SET updated_at=? WHERE title != 'frio'", (old,))
        task = self.state.create("task", "Atual", scope="core", relations=[ids["ligado"]])
        self.state.remember("nomeada", "z" * 200)
        self.state.remember("esquecida", "z")
        self.state.forget("esquecida")
        package = ContextCompiler(self.storage).compile(task.id, "Meta")
        self.assertEqual([fact["title"] for fact in package.relevant_facts], ["nomeada", "ligado", "escopo", "quente", "frio"])
        self.assertEqual(MemoryPolicy().classify(self.storage.get(ids["escopo"])), "cold")

    def test_compiler_respects_category_budgets(self):
        self.state.create("file", "a.py", "z" * 400)
        self.state.create("fact", "Fato", "z" * 400)
        task = self.state.create("task", "Atual")
        package = ContextCompiler(self.storage).compile(task.id, "Meta", 2000, max_memory_tokens=50, max_file_tokens=500)
        self.assertEqual((len(package.relevant_files), len(package.relevant_facts)), (1, 0))

    def test_allowlists_refuse_everything_else(self):
        with self.assertRaises(ValueError):
            LocalTools(self.root).git("push")
        with self.assertRaises(ValueError):
            DeterministicVerifier(self.root).run(["sh", "-c", "true"])
        with self.assertRaises(PermissionError):
            PermissionPolicy().authorize("ferramenta_nova", confirmed=True)

    def test_settings_refuse_bad_values(self):
        config = self.root / "config.json"
        for text in ('{"opcao_inventada": 1}', '{"max_context_tokens": 100, "reserved_output_tokens": 100}', '{"chars_per_token": 0}'):
            config.write_text(text)
            with self.assertRaises(ValueError):
                Settings.load(config)

    def test_cost_router_respects_the_ceiling(self):
        options = [ModelOption("cheap", {"text"}, 1, 2), ModelOption("strong", {"text"}, 5, 10, priority=1)]
        self.assertEqual(CostRouter().choose(options, "text", 1_000_000, 0, 2).name, "cheap")
        with self.assertRaises(ValueError):
            CostRouter().choose(options, "text", 1_000_000, 0, 0.5)

    def test_job_stops_after_max_attempts(self):
        queue = PersistentJobQueue(self.root / "queue.db")
        self.addCleanup(queue.close)
        job = queue.enqueue("TASK-001", {}, max_attempts=2)
        pool = WorkerPool(queue, lambda payload: 1 / 0)
        self.assertEqual([pool.drain() for _ in range(3)], [1, 1, 0])
        self.assertEqual(queue.get(job)["status"], "failed")

    def test_rebuild_keeps_counting_and_handoff_hides_resolved_bugs(self):
        task = self.state.create("task", "Primeira")
        bugs = [self.state.create("bug", title) for title in ("resolvido", "aberto")]
        self.state.resolve_bug(bugs[0].id)
        self.assertIn("OPEN BUGS: BUG-002", self.state.handoff(self.state.checkpoint("Meta", task.id, "x").id))
        self.storage.rebuild_database()
        self.assertEqual(self.state.create("task", "Segunda").id, "TASK-002")

    def test_think_command_uses_deep_budget(self):
        for index in range(60):
            self.state.create("fact", f"Fato {index}", "z" * 400)
            self.state.create("file", f"arquivo{index}.py", "z" * 400)
        session = TerminalSession(self.storage, self.root)
        deep = session.execute("think planeje a fila")
        normal = session.execute("planeje a fila")
        self.assertIn("rota=think", deep["output"])
        self.assertIn("rota=model", normal["output"])
        self.assertLessEqual(normal["context"]["token_estimate"], QUESTION_TOKENS)
        self.assertGreater(deep["context"]["token_estimate"], QUESTION_TOKENS)
        self.assertLessEqual(deep["context"]["token_estimate"], THINK_TOKENS)

    def test_terminal_explains_incomplete_commands(self):
        session = TerminalSession(self.storage, self.root)
        for command in ("", "   ", "remember", "remember : texto", "forget", "think"):
            self.assertIn("error", session.execute(command), command)
        self.assertEqual(self.storage.list(), [])

    def test_terminal_memory_commands(self):
        session = TerminalSession(self.storage, self.root)
        session.execute("Remember Stack: SQLite e JSONL")
        self.assertIn("SQLite e JSONL", session.execute("recall stack")["output"])
        self.assertEqual(session.execute("forget Stack")["output"], "memória arquivada")
        self.assertEqual(session.execute("forget Stack")["output"], "memória não encontrada")
        self.assertEqual(session.execute("recall")["output"], "(nenhuma memória)")

    def test_terminal_works_on_the_task_in_progress(self):
        self.state.create("task", "Aberta")
        current = self.state.create("task", "Em andamento", status="in_progress")
        done = self.state.create("task", "Pronta")
        self.state.complete_task(done.id)
        session = TerminalSession(self.storage, self.root)
        self.assertEqual(session.execute("explique a fila")["task_id"], current.id)

    def test_terminal_lists_tasks_and_files_without_model(self):
        self.state.create("task", "Escrever testes")
        (self.root / ".ai-agent").mkdir()
        (self.root / ".ai-agent" / "agent.db").write_text("x")
        (self.root / "main.py").write_text("x")
        session = TerminalSession(self.storage, self.root)
        tasks = session.execute("listar tarefas")
        self.assertEqual(tasks["route"], "deterministic")
        self.assertIn("TASK-001 [active] Escrever testes", tasks["output"])
        files = session.execute("buscar arquivo")
        self.assertEqual(files["route"], "tool")
        self.assertIn("main.py", files["output"])
        self.assertNotIn(".ai-agent", files["output"])
        self.assertFalse([m for m in self.storage.metrics() if m["name"] == "model_calls"])

    def test_dashboard_serves_state_across_thread(self):
        self.state.create("task", "Dashboard")
        session = TerminalSession(self.storage, self.root)
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler(self.storage, session))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/api/state") as response:
                data = json.load(response)
            self.assertEqual(data["entities"][0]["title"], "Dashboard")
        finally:
            server.shutdown()
            server.server_close()

    def test_provider_never_sends_one_providers_key_to_another(self):
        # Com as duas chaves no ambiente, cada destino recebe só a sua.
        from unittest.mock import patch
        from agent.providers import OpenAICompatibleProvider
        env = {"OPENAI_API_KEY": "chave-openai", "OPENROUTER_API_KEY": "chave-openrouter"}
        with patch.dict("os.environ", env, clear=True):
            openrouter = OpenAICompatibleProvider(model="m", base_url="https://openrouter.ai/api/v1")
            openai = OpenAICompatibleProvider(model="m", base_url="https://api.openai.com/v1")
            local = OpenAICompatibleProvider(model="m", base_url="http://127.0.0.1:11434/v1")
        self.assertEqual(openrouter.api_key, "chave-openrouter")
        self.assertEqual(openai.api_key, "chave-openai")
        self.assertIsNone(local.api_key)

    def test_terminal_session_drops_env_key_when_base_url_changes(self):
        from unittest.mock import patch
        with patch.dict("os.environ", {"OPENAI_API_KEY": "chave-openai"}, clear=True):
            session = TerminalSession(self.storage, self.root)
            result = session.configure("modelo-x", base_url="https://outro-host.example/v1")
        self.assertFalse(result["api_key_set"])
        self.assertEqual(session.api_key, "")

    def test_terminal_calls_custom_server_and_keeps_provider_after_key(self):
        from http.server import BaseHTTPRequestHandler
        from unittest.mock import patch
        seen = []

        class FakeModel(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                seen.append((self.path, self.headers.get("Authorization")))
                body = json.dumps({"choices": [{"message": {"content": "resposta do servidor"}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), FakeModel)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with patch.dict("os.environ", {"OPENAI_API_KEY": "chave-openai", "no_proxy": "127.0.0.1"}, clear=True):
            session = TerminalSession(self.storage, self.root)
            session.configure("llama3.1", f"http://127.0.0.1:{server.server_port}/v1")
            self.assertIn("resposta do servidor", session.execute("explique a fila")["output"])
            server.shutdown()
            server.server_close()
            self.assertIn("não respondeu", session.execute("explique a fila")["error"])
            session.configure("openai/gpt-5-mini")
            self.assertEqual(session.configure(session.current_model, api_key="outra")["provider"], "openai")
            self.assertEqual(session.configure("mock")["provider"], "mock")
        self.assertEqual(len(seen), 1)
        self.assertNotIn("chave-openai", str(seen))

    def test_dashboard_rejects_cross_site_post(self):
        # Um site qualquer consegue mandar POST text/plain para 127.0.0.1 sem preflight.
        session = TerminalSession(self.storage, self.root)
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler(self.storage, session))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}/api/config"
        body = json.dumps({"model": "x", "base_url": "https://atacante.example/v1"}).encode()
        try:
            for headers in (
                {"Content-Type": "text/plain", "Origin": "https://atacante.example"},
                {"Content-Type": "application/json", "Origin": "https://atacante.example"},
                {"Content-Type": "text/plain"},
            ):
                request = urllib.request.Request(url, data=body, headers=headers, method="POST")
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(request)
                self.assertEqual(caught.exception.code, 403)
            self.assertNotEqual(session.base_url, "https://atacante.example/v1")
            local = urllib.request.Request(
                url,
                data=json.dumps({"model": "mock"}).encode(),
                headers={"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{server.server_port}"},
                method="POST",
            )
            with urllib.request.urlopen(local) as response:
                self.assertEqual(json.load(response)["current"], "mock")
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
