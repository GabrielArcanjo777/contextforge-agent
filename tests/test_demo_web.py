import json
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

from build_demo import build, python_files  # noqa: E402

# roda só com o que está no agent.zip, em outro processo, como o Pyodide faz
SCRIPT = """
import json, sys
sys.path[:0] = [sys.argv[1]]
from bridge import Demo
demo = Demo(sys.argv[1])
steps = [demo.overview(), demo.ask("Como economizar tokens?"), demo.remember("Deploy", "Nunca na sexta"),
         demo.ask("Posso publicar?"), demo.ask("listar tarefas"), demo.ask("think"), demo.remember("!!", "x"),
         demo.remember("Longa", "z" * 2400), demo.ask("E agora?")]
demo.storage.close()
print(json.dumps([json.loads(step) for step in steps]))
"""


class DemoWebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.site = build(Path(cls.temp.name) / "site")
        project = Path(cls.temp.name) / "projeto"
        with zipfile.ZipFile(cls.site / "agent.zip") as bundle:
            bundle.extractall(project)
        run = subprocess.run([sys.executable, "-I", "-c", SCRIPT, str(project)], capture_output=True, text=True, cwd=cls.temp.name)
        assert run.returncode == 0, run.stderr
        cls.start, cls.first, cls.saved, cls.second, cls.tasks, cls.incomplete, cls.unnamed, _, cls.last = json.loads(run.stdout)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def item(self, step, item_id):
        return next(item for item in step["items"] if item["id"] == item_id)

    def test_bundle_has_the_current_code_and_is_reproducible(self):
        with zipfile.ZipFile(self.site / "agent.zip") as bundle:
            self.assertEqual({name: bundle.read(name) for name in bundle.namelist()}, {name: path.read_bytes() for name, path in python_files().items()})
        again = build(Path(self.temp.name) / "again")
        for path in self.site.rglob("*"):
            if path.is_file():
                self.assertEqual(path.read_bytes(), (again / path.relative_to(self.site)).read_bytes(), path.name)

    def test_nexus_page_brings_everything_it_uses(self):
        folder = self.site / "nexus"
        text = "".join((folder / name).read_text(encoding="utf-8") for name in ("index.html", "pagina.css"))
        used = set(re.findall(r'(?:src="|href="|url\()([\w-]+\.\w+)', text))
        self.assertGreaterEqual(used, {"rede.js", "pagina.js", "pagina.css", "app.jpg"})
        for name in used:
            self.assertTrue((folder / name).is_file(), name)

    def test_page_numbers_come_from_the_agent(self):
        self.assertEqual(self.start["used_tokens"], 0)
        self.assertEqual(self.first["raw_tokens"], self.start["raw_tokens"])
        self.assertIn(f"contexto={self.first['used_tokens']} tokens", self.first["output"])
        self.assertLessEqual(self.first["used_tokens"], self.first["budget"])
        self.assertLess(self.first["used_tokens"], self.first["raw_tokens"])

    def test_memory_and_checkpoint_persist_between_questions(self):
        self.assertFalse(self.item(self.saved, "MEM-DEPLOY")["used"])
        self.assertTrue(self.item(self.second, "MEM-DEPLOY")["used"])
        self.item(self.second, "CHK-001")

    def test_items_explain_the_choice(self):
        self.assertEqual(self.first["items"][0]["reason"], "é a tarefa atual")
        self.assertEqual(self.item(self.first, "TASK-002")["reason"], "é de outra tarefa")
        self.assertEqual(self.item(self.last, "CHK-001")["reason"], "já existe um checkpoint mais novo")
        self.assertEqual(self.item(self.last, "MEM-LONGA")["reason"], "não coube no limite de 500 tokens")

    def test_answers_without_model_and_errors(self):
        self.assertEqual((self.tasks["route"], self.tasks["used_tokens"]), ("deterministic", 0))
        self.assertIn("uso: think", self.incomplete["error"])
        self.assertIn("error", self.unnamed)


if __name__ == "__main__":
    unittest.main()
