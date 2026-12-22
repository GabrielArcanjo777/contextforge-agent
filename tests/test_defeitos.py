"""Defeitos encontrados na auditoria de 22/dez/2026. Cada teste falhava antes da correção."""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from agent.config import Settings
from agent.context import ContextCompiler, TokenEstimator
from agent.dashboard import TerminalSession, handler
from agent.governance import Redactor
from agent.indexing import MultiLanguageIndexer
from agent.integrations import GitHubAdapter
from agent.models import Entity
from agent.orchestration import PersistentJobQueue
from agent.providers import OpenAICompatibleProvider
from agent.runtime import Orchestrator
from agent.state import StateEngine
from agent.storage import Storage
from agent.tools import LocalTools
from agent.verifier import DeterministicVerifier

REPO = Path(__file__).resolve().parents[1]
KEYS = {"OPENAI_API_KEY": "chave-openai", "OPENROUTER_API_KEY": "chave-openrouter", "GITHUB_TOKEN": "chave-github", "no_proxy": "*"}

# vários processos criando ao mesmo tempo no mesmo banco
CREATE_MANY = """
import sys
from pathlib import Path
from agent.state import StateEngine
from agent.storage import Storage
root = Path(sys.argv[1])
state = StateEngine(Storage(root / "agent.db", root / "events.jsonl"))
print("pronto", flush=True)
sys.stdin.readline()
for index in range(150):
    state.create("fact", f"{sys.argv[2]}-{index}")
"""

CLAIM_MANY = """
import sys
from agent.models import Entity
from agent.orchestration import PersistentJobQueue
queue = PersistentJobQueue(sys.argv[1])
print("pronto", flush=True)
sys.stdin.readline()
while (job := queue.claim()) is not None:
    print(job["id"])
"""


class TempCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "projeto"
        self.root.mkdir()
        self.storage = Storage(self.root / "agent.db", self.root / "events.jsonl")
        self.addCleanup(self.storage.close)
        self.state = StateEngine(self.storage)

    def server(self, handler_class):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_class)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server.server_port

    def fake_api(self, body=b"{}", redirect=None):
        """Servidor local que anota o Authorization recebido e devolve sempre a mesma resposta."""
        seen = []

        class Fake(BaseHTTPRequestHandler):
            def do_GET(self):
                self.rfile.read(int(self.headers.get("Content-Length", 0)))
                seen.append(self.headers.get("Authorization"))
                self.send_response(302 if redirect else 200)
                if redirect:
                    self.send_header("Location", redirect)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            do_POST = do_GET

            def log_message(self, *args):
                return

        return self.server(Fake), seen


class KeyTests(TempCase):
    def setUp(self):
        super().setUp()
        environment = patch.dict("os.environ", KEYS)
        environment.start()
        self.addCleanup(environment.stop)

    def key_sent(self, session):
        provider = session._provider()
        return provider.base_url, provider._headers().get("Authorization")

    def test_openai_base_url_from_environment_does_not_receive_the_openai_key(self):
        for base_url in ("https://proxy.example/v1", "https://openrouter.ai/api/v1"):
            with patch.dict("os.environ", {"OPENAI_BASE_URL": base_url}):
                session = TerminalSession(self.storage, self.root)
                session.configure("modelo")
                self.assertEqual(session._provider().base_url, base_url)
                self.assertNotIn("chave-openai", str(self.key_sent(session)))

    def test_key_command_stays_on_the_active_provider(self):
        # o OpenRouter tem modelos chamados openai/...; key não pode levar a chave dele para a OpenAI
        session = TerminalSession(self.storage, self.root)
        session.run_line("use openrouter/openai/gpt-5-mini")
        session.run_line("key nova-do-openrouter")
        self.assertEqual(self.key_sent(session), ("https://openrouter.ai/api/v1", "Bearer nova-do-openrouter"))
        self.assertEqual((session.provider_name, session.current_model), ("openrouter", "openai/gpt-5-mini"))

    def test_explicit_address_wins_over_the_model_prefix(self):
        session = TerminalSession(self.storage, self.root)
        session.run_line("use openai/gpt-oss-20b http://127.0.0.1:1234/v1")
        self.assertEqual(self.key_sent(session), ("http://127.0.0.1:1234/v1", None))
        self.assertEqual(session.current_model, "openai/gpt-oss-20b")

    def test_environment_key_never_travels_without_https(self):
        self.assertIsNone(OpenAICompatibleProvider("m", base_url="http://api.openai.com/v1").api_key)

    def test_redirect_to_another_host_drops_the_key(self):
        target, seen = self.fake_api(b'{"choices": [{"message": {"content": "ok"}}]}')
        port, first = self.fake_api(redirect=f"http://localhost:{target}/x")
        base_url = f"http://127.0.0.1:{port}"
        OpenAICompatibleProvider("m", api_key="segredo", base_url=base_url).execute("oi", {})
        GitHubAdapter(token="segredo", base_url=base_url).issues("a/b")
        self.assertEqual(first, ["Bearer segredo"] * 2)
        self.assertEqual(seen, [None, None])

    def test_github_token_from_environment_only_goes_to_github(self):
        self.assertEqual(GitHubAdapter().client.headers["Authorization"], "Bearer chave-github")
        for base_url in ("https://outro.example", "http://api.github.com"):
            self.assertNotIn("Authorization", GitHubAdapter(base_url=base_url).client.headers)


class TerminalTests(TempCase):
    def test_model_shown_is_the_one_that_answers(self):
        with patch.dict("os.environ", {"OPENAI_MODEL": "gpt-x"}):
            session = TerminalSession(self.storage, self.root)
        self.assertIn("modelo=mock", session.execute("explique a fila")["output"])
        port, _ = self.fake_api(b'{"choices": [{"message": {"content": "ok"}}]}')
        with patch.dict("os.environ", {"no_proxy": "*"}):
            session.configure("comum", f"http://127.0.0.1:{port}")
            session.think_model = "profundo"
            self.assertIn("modelo=profundo", session.execute("think explique")["output"])

    def test_bad_server_is_an_error_and_not_a_crash(self):
        bodies = (b"<html>", b"[]", b'{"choices": []}', b'{"choices": [{"message": null}]}', b'{"output": [{"content": null}]}', b'{"error": {"message": "sem credito"}}')
        addresses = ["foo", "http://localhost:abc/v1", "http://[::1/v1"]
        addresses += [f"http://127.0.0.1:{self.fake_api(body)[0]}" for body in bodies]
        with patch.dict("os.environ", {"no_proxy": "*"}):
            for address in addresses:
                session = TerminalSession(self.storage, self.root)
                session.configure("m", address)
                self.assertIn("error", session.execute("explique a fila"), address)

    def test_incomplete_use_and_key(self):
        session = TerminalSession(self.storage, self.root)
        for line in ("use", "key", "key abc"):
            self.assertIn("error", session.run_line(line), line)

    def test_memories_with_similar_names_do_not_overwrite_each_other(self):
        prefix = "regra muito comprida sobre a publicação do projeto "
        for name in ("C++", "C#", prefix + "um", prefix + "dois"):
            self.state.remember(name, f"texto de {name}")
        self.assertEqual({e.title: e.body for e in self.state.recall()}, {n: f"texto de {n}" for n in ("C++", "C#", prefix + "um", prefix + "dois")})
        self.state.remember("c#", "novo")
        self.assertEqual(len(self.state.recall()), 4)
        self.assertTrue(self.state.forget("C#"))
        self.assertFalse(self.state.forget("C"))
        self.assertEqual([e.title for e in self.state.recall("texto de C")], ["C++"])


class PanelTests(TempCase):
    def setUp(self):
        super().setUp()
        self.session = TerminalSession(self.storage, self.root)
        self.port = self.server(handler(self.storage, self.session))

    def raw(self, method, path, body=b"", host=None, length=None):
        host = host or f"127.0.0.1:{self.port}"
        head = f"{method} {path} HTTP/1.1\r\nHost: {host}\r\nContent-Type: application/json\r\nContent-Length: {length or len(body)}\r\n\r\n"
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as connection:
            connection.sendall(head.encode() + body)
            answer = b""
            while chunk := connection.recv(65536):
                answer += chunk
        self.assertTrue(answer, f"conexão fechada sem resposta: {body}")
        return int(answer.split()[1]), answer.partition(b"\r\n\r\n")[2]

    def test_dns_rebinding_cannot_read_or_write(self):
        self.state.create("fact", "segredo do projeto")
        for path in ("/", "/api/state", "/api/models"):
            status, body = self.raw("GET", path, host=f"atacante.example:{self.port}")
            self.assertEqual(status, 403, path)
            self.assertNotIn(b"segredo", body)
        self.assertEqual(self.raw("POST", "/api/exec", b'{"command": "state"}', host="atacante.example")[0], 403)
        for host in (f"localhost:{self.port}", "127.0.0.1", f"[::1]:{self.port}"):
            self.assertEqual(self.raw("GET", "/api/state", host=host)[0], 200, host)

    def test_bad_body_gets_400(self):
        with patch("sys.stderr"):
            for body in (b"[]", b"5", b"{quebrado", b'{"command": 5}', b'{"command": null}', b'{"command": "\\ud800"}'):
                self.assertEqual(self.raw("POST", "/api/exec", body)[0], 400, body)
            for length in ("abc", "-1"):
                self.assertEqual(self.raw("POST", "/api/exec", b"{}", length=length)[0], 400, length)
        self.assertEqual(self.raw("POST", "/api/exec", b'{"command": "state"}')[0], 200)

    def test_use_and_key_work_and_the_key_is_not_logged(self):
        self.raw("POST", "/api/exec", b'{"command": "use openrouter/openai/gpt-5-mini"}')
        self.raw("POST", "/api/exec", b'{"command": "key minha-chave"}')
        self.assertEqual((self.session.provider_name, self.session.api_key), ("openrouter", "minha-chave"))
        log = self.root / "events.jsonl"
        self.assertNotIn("minha-chave", log.read_text(encoding="utf-8") if log.exists() else "")
        # o nome tem que ser igual ao da lista do painel, senão a tela marca outro modelo
        self.assertEqual(json.loads(self.raw("GET", "/api/models")[1])["current"], "openrouter/openai/gpt-5-mini")


class StorageTests(TempCase):
    def run_together(self, script, *arguments):
        environment = {**os.environ, "PYTHONPATH": str(REPO)}
        processes = [subprocess.Popen([sys.executable, "-c", script, str(arguments[0]), str(n)], env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) for n in range(3)]
        for process in processes:
            process.stdout.readline()
        for process in processes:
            process.stdin.write("\n")
            process.stdin.flush()
        outputs = [process.communicate(timeout=120)[0] for process in processes]
        self.assertEqual([process.returncode for process in processes], [0, 0, 0])
        return outputs

    def between_read_and_write(self, connection, action):
        """Roda action quando a transação começa: antes da correção, a leitura já tinha acontecido."""
        pending = [action]
        connection.set_trace_callback(lambda sql: pending.pop()() if pending and sql.startswith("BEGIN") else None)

    def test_other_process_cannot_enter_between_read_and_write(self):
        other = Storage(self.storage.db_path, self.storage.event_path)
        self.addCleanup(other.close)
        ids = []
        self.between_read_and_write(self.storage.connection, lambda: ids.append(other.next_id("fact")))
        ids.append(self.storage.next_id("fact"))
        self.assertEqual(sorted(ids), ["FACT-001", "FACT-002"])

        first, second = (PersistentJobQueue(self.root / "jobs.db") for _ in range(2))
        self.addCleanup(first.close)
        self.addCleanup(second.close)
        first.enqueue("TASK-001", {})
        claimed = []
        self.between_read_and_write(first.connection, lambda: claimed.append(second.claim()))
        claimed.append(first.claim())
        self.assertEqual(len([job for job in claimed if job]), 1)

    def test_processes_do_not_reuse_ids(self):
        self.run_together(CREATE_MANY, self.root)
        self.assertEqual(len(self.storage.list()), 450)
        self.assertEqual(len(self.storage.events()), 450)

    def test_processes_do_not_claim_the_same_job(self):
        path = self.root / "jobs.db"
        queue = PersistentJobQueue(path)
        self.addCleanup(queue.close)
        for index in range(200):
            queue.enqueue("TASK-001", {"n": index})
        claimed = [line for output in self.run_together(CLAIM_MANY, path) for line in output.split()]
        self.assertEqual(len(claimed), len(set(claimed)))
        self.assertEqual(len(claimed), 200)

    def test_log_survives_unicode_line_separators(self):
        body = "colado do Word\u2028segunda linha\u2029terceira\x85quarta"
        fact = self.state.create("fact", "Texto", body)
        self.assertEqual(self.storage.rebuild_database(), 1)
        self.assertEqual(self.storage.get(fact.id).body, body)

    def test_database_and_log_do_not_diverge_when_the_log_fails(self):
        with patch.object(self.storage, "append_event", side_effect=OSError("disco cheio")), self.assertRaises(OSError):
            self.storage.save(Entity("FACT-009", "fact", "x"))
        self.assertIsNone(self.storage.get("FACT-009"))

    def test_rebuild_without_log_keeps_the_database(self):
        fact = self.state.create("fact", "Único")
        (self.root / "events.jsonl").unlink()
        with self.assertRaises(ValueError):
            self.storage.rebuild_database()
        self.assertIsNotNone(self.storage.get(fact.id))


class BudgetTests(TempCase):
    def test_huge_current_task_is_cut_to_the_budget(self):
        for body in ("palavra " * 5000, '"\n' * 5000):
            task = self.state.create("task", "Grande", body)
            for budget in (300, 2000):
                package = ContextCompiler(self.storage).compile(task.id, "Meta", budget)
                self.assertLessEqual(TokenEstimator().estimate(package.for_model()), budget)
                self.assertTrue(package.current_task["body"].startswith(body[:50]))
        self.assertEqual(self.storage.get(task.id).body, body)

    def test_chars_per_token_setting_is_used(self):
        runtime = Orchestrator(self.storage, self.root, settings=Settings(chars_per_token=2))
        self.assertEqual(runtime.compiler.estimator.chars_per_token, 2)


class ToolTests(TempCase):
    def cli(self, *arguments, workspace=None, env=None):
        command = [sys.executable, "-m", "agent", *arguments, "--workspace", str(workspace or self.root)]
        return subprocess.run(command, cwd=REPO, capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)

    def test_cli_explains_bad_input(self):
        (self.root / "ruim.py").write_text("def (")
        busy = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(busy.close)
        broken = self.root / "quebrado"
        (broken / ".ai-agent").mkdir(parents=True)
        (broken / ".ai-agent" / "agent.db").write_bytes(b"isto nao e um banco" * 300)
        self.cli("create", "--kind", "decision", "--title", "x")
        cases = [(("complete", "--id", "NADA"), None), (("complete", "--id", "DEC-001"), None), (("analyze", "--path", "nao.py"), None),
                 (("analyze", "--path", "ruim.py"), None), (("serve", "--port", str(busy.getsockname()[1])), None), (("serve", "--port", "99999"), None), (("rebuild",), broken)]
        for arguments, workspace in cases:
            result = self.cli(*arguments, workspace=workspace)
            self.assertEqual(result.returncode, 2, (arguments, result.stderr))
            self.assertNotIn("Traceback", result.stderr, arguments)

    def test_analyze_stays_inside_the_project(self):
        (self.root.parent / "fora.py").write_text("def segredo(): pass")
        for path in ("../fora.py", str(self.root.parent / "fora.py")):
            result = self.cli("analyze", "--path", path)
            self.assertNotIn("segredo", result.stdout)
            self.assertNotEqual(result.returncode, 0)

    def test_verify_exit_code_follows_the_tests(self):
        tests = self.root / "tests"
        tests.mkdir()
        template = "import unittest\nclass T(unittest.TestCase):\n    def test_x(self): self.assertTrue({})\n"
        for value, expected in ((True, 0), (False, 1)):
            (tests / "test_x.py").write_text(template.format(value))
            shutil.rmtree(tests / "__pycache__", ignore_errors=True)
            self.assertEqual(self.cli("verify").returncode, expected)

    def test_verifier_works_without_python_in_path(self):
        with patch.dict("os.environ", {"PATH": str(self.root)}):
            self.assertTrue(DeterministicVerifier(self.root).run(["python", "-c", "pass"]).passed)

    def test_git_and_index_do_not_leave_the_project(self):
        outer = self.root.parent
        subprocess.run(["git", "init", "-q"], cwd=outer, check=True)
        (outer / "Vizinho.java").write_text("class SegredoVizinho {}")
        (self.root / "Dentro.java").write_text("class Dentro {}")
        status = LocalTools(self.root).git("status")
        self.assertIn("./", status)
        self.assertNotIn("Vizinho", status)
        try:
            (self.root / "link.java").symlink_to(outer / "Vizinho.java")
        except OSError:
            self.skipTest("sem permissão para criar link")
        names = [symbol["name"] for item in MultiLanguageIndexer().index_tree(self.root) for symbol in item["symbols"]]
        self.assertEqual(names, ["Dentro"])

    def test_indexer_does_not_hang_on_long_lines(self):
        source = self.root / "Longo.java"
        source.write_text("class A {}\nx" + " " * 3000 + ";\npublic static int soma(int a) {}\n")
        started = time.perf_counter()
        symbols = MultiLanguageIndexer().analyze(source)["symbols"]
        self.assertLess(time.perf_counter() - started, 5)
        self.assertEqual([symbol["name"] for symbol in symbols], ["A", "soma"])

    def test_tree_sitter_gets_names_it_knows(self):
        # módulo falso no lugar do extra: com o de verdade, "c_sharp" dava LookupError e .txt dava KeyError
        asked = []

        def get_parser(language):
            asked.append(language)
            node = SimpleNamespace(type="raiz", children=[])
            return SimpleNamespace(parse=lambda source: SimpleNamespace(root_node=node))

        with patch.dict("sys.modules", {"tree_sitter_language_pack": SimpleNamespace(get_parser=get_parser)}):
            for name, engine in (("A.cs", "tree-sitter"), ("notas.txt", "builtin")):
                (self.root / name).write_text("x")
                self.assertEqual(MultiLanguageIndexer().analyze(self.root / name)["engine"], engine)
        self.assertEqual(asked, ["csharp"])

    def test_redactor_masks_json(self):
        text = Redactor().redact('{"password": "hunter2", "api_key":"abc123", "nome": "Ana"}')
        self.assertNotIn("hunter2", text)
        self.assertNotIn("abc123", text)
        self.assertIn("Ana", text)

    def test_secrets_guard_reads_accented_names_and_other_key_formats(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        fakes = {"configuração.txt": "sk-or-v1-" + "a1" * 16, "github.txt": "ghp_" + "a1" * 18, "servico.txt": "sk-svcacct-" + "a1" * 16}
        for name, key in fakes.items():
            (self.root / name).write_text(key)
        subprocess.run(["git", "add", *fakes], cwd=self.root, check=True)
        result = subprocess.run([sys.executable, str(REPO / "scripts/check_secrets.py")], cwd=self.root, capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(result.returncode, 1)
        for name in fakes:
            self.assertIn(name, result.stdout)


if __name__ == "__main__":
    unittest.main()
