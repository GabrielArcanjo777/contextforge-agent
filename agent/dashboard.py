from __future__ import annotations

import json
import urllib.parse
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .storage import Storage


HTML = r"""<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'>
<title>ContextForge Terminal</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{background:#0a0e0a;color:#33ff66;font:14px/1.5 'Cascadia Mono','JetBrains Mono',Consolas,monospace;height:100vh;display:flex;flex-direction:column}
#bar{display:flex;gap:10px;align-items:center;padding:8px 12px;background:#0d1a0d;border-bottom:1px solid #1f3d1f;flex-wrap:wrap}
#bar .logo{color:#00ff9d;font-weight:700;text-shadow:0 0 8px #00ff9d66}
#bar select,#bar input{background:#050805;border:1px solid #1f3d1f;color:#33ff66;padding:5px 8px;font:inherit;border-radius:4px}
#bar input{width:150px}
#bar button{background:#0f2f0f;border:1px solid #2f5d2f;color:#7dff9d;padding:5px 14px;font:inherit;border-radius:4px;cursor:pointer}
#bar button:hover{background:#1a4a1a}
.mut{color:#2a7d4a;font-size:12px}
#term{flex:1;overflow-y:auto;padding:12px 14px;white-space:pre-wrap;word-break:break-word}
#term .in{color:#00d4ff}
#term .ok{color:#33ff66}
#term .err{color:#ff5555}
#term .sys{color:#8b949e}
#term .hdr{color:#00ff9d}
#inputline{display:flex;gap:8px;padding:10px 14px;background:#0d1a0d;border-top:1px solid #1f3d1f}
#prompt{color:#00ff9d}
#cmd{flex:1;background:transparent;border:none;outline:none;color:#e6ffe6;font:inherit;caret-color:#33ff66}
</style></head>
<body>
<div id='bar'>
<span class='logo'>┌─[ContextForge v3.0.0]</span>
<label class='mut'>modelo:</label>
<select id='model'></select>
<label class='mut'>base_url:</label><input id='baseurl' placeholder='http://127.0.0.1:11434/v1'>
<label class='mut'>api_key:</label><input id='apikey' type='password' placeholder='(env OPENAI_API_KEY)'>
<button id='save'>ativar</button>
<span id='status' class='mut'></span>
</div>
<div id='term'></div>
<div id='inputline'><span id='prompt'>root@contextforge:~#</span><input id='cmd' autofocus autocomplete='off' spellcheck='false'></div>
<script>
const term=document.getElementById('term'),cmd=document.getElementById('cmd'),model=document.getElementById('model');
function print(cls,txt){const d=document.createElement('div');d.className=cls;d.textContent=txt;term.appendChild(d);term.scrollTop=term.scrollHeight}
function banner(){print('hdr',`┌──(root㉿contextforge)-[~]\n└─# ContextForge Agent v3.0.0 — terminal econômico de contexto`);print('sys',"comandos: help | state | tasks | use <modelo> | qualquer outro texto vira tarefa pro agente (roteador + Context Compiler)")}
async function api(path,opts){const r=await fetch(path,opts);return r.json()}
async function loadModels(){const d=await api('/api/models');model.innerHTML='';for(const m of d.models){const o=document.createElement('option');o.value=m.name;o.textContent=m.name+(m.kind==='mock'?' (local, grátis)':'');if(m.name===d.current)o.selected=true;model.appendChild(o)}document.getElementById('status').textContent='ativo: '+d.current}
document.getElementById('save').onclick=async()=>{const d=await api('/api/config',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({model:model.value,base_url:baseurl.value,api_key:apikey.value})});print('sys','config: '+JSON.stringify(d));loadModels()};
async function run(text){print('in','root@contextforge:~# '+text);
 if(text==='help'){banner();return}
 if(text==='clear'){term.innerHTML='';return}
 try{const d=await api('/api/exec',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({command:text})});
  if(d.error)print('err',d.error);else print('ok',d.output);if(/^use\s/i.test(text))loadModels()}catch(e){print('err','falha: '+e.message)}}
cmd.addEventListener('keydown',e=>{if(e.key==='Enter'&&cmd.value.trim()){run(cmd.value.trim());cmd.value=''}});
banner();loadModels();
</script></body></html>"""


# orçamento de contexto de uma pergunta normal e do comando think
QUESTION_TOKENS = 2000
THINK_TOKENS = 6000


LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


class TerminalSession:
    """Executa comandos do terminal web contra o workspace com Context Compiler."""

    def __init__(self, storage: Storage, workspace: Path):
        from .providers import key_env_for
        self.storage = storage
        self.workspace = workspace
        self.current_model = "mock"
        self.think_model = os.environ.get("OPENAI_THINK_MODEL", "")
        self.base_url = os.environ.get("OPENAI_BASE_URL", "")
        # OPENAI_BASE_URL pode apontar para outro host, que não recebe a chave da OpenAI
        openai = not self.base_url or key_env_for(self.base_url) == "OPENAI_API_KEY"
        self.api_key = os.environ.get("OPENAI_API_KEY", "") if openai else ""
        self.provider_name = "mock"
        self.max_context_tokens = QUESTION_TOKENS

    def available_models(self) -> list[dict]:
        from .providers import CLOUD_PROVIDERS, load_dotenv_key
        models = [{"name": "mock", "kind": "mock"}]
        for provider, spec in CLOUD_PROVIDERS.items():
            if load_dotenv_key(spec["key_env"]):
                for model_name in spec["models"]:
                    models.append({"name": f"{provider}/{model_name}", "kind": provider})
        return models

    def configure(self, model: str, base_url: str = "", api_key: str = "") -> dict:
        from .providers import CLOUD_PROVIDERS, load_dotenv_key
        self.current_model = model or "mock"
        self.provider_name = "mock"
        spec = CLOUD_PROVIDERS.get(model.split("/", 1)[0]) if "/" in model else None
        if spec and base_url in ("", spec["base_url"]):
            # formato provedor/modelo, ex.: openrouter/moonshotai/kimi-k3. Com outro endereço
            # é só o nome do modelo: openai/gpt-oss-20b num servidor local não vai para a OpenAI
            self.provider_name, model_name = model.split("/", 1)
            self.current_model = model_name
            self.base_url = spec["base_url"]
            self.api_key = api_key or load_dotenv_key(spec["key_env"]) or ""
        elif self.current_model != "mock":
            # mantém o provedor quando o endereço não muda (ex.: comando key depois de use)
            host_kept = not base_url or base_url == self.base_url
            self.provider_name = next((name for name, spec in CLOUD_PROVIDERS.items() if host_kept and spec["base_url"] == self.base_url), "custom")
            if base_url and base_url != self.base_url:
                # Endereço novo: a chave antiga não pode seguir para outro host.
                self.base_url = base_url
                self.api_key = ""
            if api_key:
                self.api_key = api_key
        return {"current": self.current_model, "provider": self.provider_name, "base_url": self.base_url or None, "api_key_set": bool(self.api_key)}

    def _provider(self, deep: bool = False):
        if self.provider_name == "mock" or self.current_model == "mock":
            from .runtime import MockModel
            return MockModel()
        from .providers import OpenAICompatibleProvider
        model = self.think_model if deep and self.think_model else self.current_model
        return OpenAICompatibleProvider(
            model=model,
            api_key=self.api_key or None,
            base_url=self.base_url or "https://api.openai.com/v1",
        )

    def _open_storage(self) -> Storage:
        """Nova conexão SQLite por chamada (ThreadingHTTPServer usa threads distintas)."""
        return Storage(self.storage.db_path, self.storage.event_path)

    def run_line(self, line: str) -> dict:
        """Uma linha do terminal: use e key mudam a sessão, o resto vai para execute()."""
        word, _, rest = line.strip().partition(" ")
        word, rest = word.lower(), rest.strip()
        if word == "use":
            if not rest:
                return {"error": "uso: use <modelo> [base_url]"}
            model, _, base_url = rest.partition(" ")
            result = self.configure(model, base_url.strip())
            return {"output": f"modelo ativo: {result['current']} provedor={result['provider']} base_url={result['base_url']} chave={'ok' if result['api_key_set'] else 'FALTA'}", "route": "config"}
        if word == "key":
            if not rest or self.current_model == "mock":
                return {"error": "uso: key <api_key>, depois de escolher o modelo com use"}
            # o endereço vai junto: openai/gpt-5-mini do OpenRouter não pode virar provedor OpenAI
            self.configure(self.current_model, self.base_url, rest)
            return {"output": "api_key definida: True", "route": "config"}
        return self.execute(line)

    def execute(self, command: str) -> dict:
        storage = self._open_storage()
        try:
            return self._execute_with_storage(storage, command)
        finally:
            storage.close()

    def _execute_with_storage(self, storage: Storage, command: str) -> dict:
        from .runtime import Orchestrator
        from .state import StateEngine

        state = StateEngine(storage)
        command = command.strip()
        if not command:
            return {"error": "comando vazio"}
        word, _, rest = command.partition(" ")
        word, rest = word.lower(), rest.strip()
        if word == "remember":
            name, _, body = rest.partition(":")
            try:
                entity = state.remember(name.strip(), body.strip() or name.strip())
            except ValueError:
                return {"error": "uso: remember <nome>: <texto>"}
            return {"output": f"memória salva: {entity.id} — {entity.title}"}
        if word == "recall":
            memories = state.recall(rest)
            lines = [f"{e.id} — {e.title}: {e.body[:120]}" for e in memories]
            return {"output": "\n".join(lines) or "(nenhuma memória)"}
        if word == "forget":
            if not rest:
                return {"error": "uso: forget <nome>"}
            return {"output": "memória arquivada" if state.forget(rest) else "memória não encontrada"}
        if word in ("state", "tasks") and not rest:
            entities = storage.list("task" if word == "tasks" else None)
            lines = [f"{e.id} [{e.kind}/{e.status}] {e.title}" for e in entities]
            return {"output": "\n".join(lines) or "(vazio)"}

        deep = word == "think"
        if deep:
            if not rest:
                return {"error": "uso: think <pergunta>"}
            command = rest

        tasks = [t for t in storage.list("task") if t.status != "completed"]
        current = next((t for t in tasks if t.status == "in_progress"), tasks[0] if tasks else None)
        task_id = current.id if current else state.create("task", "Sessão terminal", status="in_progress").id
        try:
            provider = self._provider(deep=deep)
        except ValueError as error:
            return {"error": str(error)}
        runtime = Orchestrator(storage, self.workspace, model=provider)
        budget = THINK_TOKENS if deep else self.max_context_tokens
        try:
            result = runtime.run(command, task_id, "Terminal ContextForge", max_context_tokens=budget)
        except (RuntimeError, OSError) as error:
            return {"error": f"o modelo não respondeu: {error}"}
        route = result["route"]["target"]
        inner = result["result"]
        if route == "model":
            ctx = inner.get("context", {})
            mode = "think" if deep else "model"
            output = f"[rota={mode} modelo={getattr(provider, 'model', 'mock')} ctx={ctx.get('token_estimate', '?')} tokens]\n{inner.get('response', '')}"
            return {"output": output, "route": mode, "task_id": task_id, "context": ctx}
        if route == "deterministic":
            lines = [f"{t['id']} [{t['status']}] {t['title']}" for t in inner["tasks"]]
            output = "[rota=deterministic] direto do SQLite, sem modelo\n" + ("\n".join(lines) or "(nenhuma tarefa)")
        else:
            files = inner["files"]
            shown = files[:40] + ([f"... e mais {len(files) - 40}"] if len(files) > 40 else [])
            output = f"[rota=tool] {len(files)} arquivos no projeto, sem modelo\n" + "\n".join(shown)
        return {"output": output, "route": route, "task_id": task_id}


def repl(storage: Storage, workspace: Path) -> None:
    """Terminal interativo estilo Kali no console (cmd/PowerShell)."""
    session = TerminalSession(storage, workspace)
    green, cyan, gray, red, reset = "\033[92m", "\033[96m", "\033[90m", "\033[91m", "\033[0m"
    print(f"""{green}┌──(root㉿contextforge)-[~]
└─# ContextForge Agent v3.0.0 — terminal econômico{reset}
{gray}comandos: help | state | tasks | use <modelo> [base_url] | key <api_key> | exit
  remember <nome>: <texto> — guarda memória nomeada (primeira a entrar no contexto)
  recall [texto] — lista memórias | forget <nome> — arquiva
  think <pergunta> — contexto maior (até {THINK_TOKENS} tokens; pergunta normal usa até {QUESTION_TOKENS}) e OPENAI_THINK_MODEL, se definido
qualquer outro texto vira tarefa do agente (roteador + Context Compiler){reset}
{gray}modelo ativo: {session.current_model} (mock = local, grátis){reset}""")
    while True:
        try:
            line = input(f"{cyan}root@contextforge:~#{reset} ").strip()
        except (EOFError, KeyboardInterrupt):
            print(f"\n{gray}saindo.{reset}")
            break
        if not line:
            continue
        if line in ("exit", "quit"):
            break
        if line == "help":
            print(f"{gray}state/tasks: estado local | use <modelo> [base_url]: troca modelo | key <api_key>: define chave | exit: sai{reset}")
            continue
        if line == "models":
            for m in session.available_models():
                tag = f" [{m['kind']}]" if m["kind"] != "mock" else " [local, grátis]"
                print(f"{gray}  {m['name']}{tag}{reset}")
            continue
        result = session.run_line(line)
        if result.get("error"):
            print(f"{red}{result['error']}{reset}")
        else:
            print(f"{gray if result.get('route') == 'config' else green}{result['output']}{reset}")


def handler(storage: Storage, session: TerminalSession):
    from .providers import CLOUD_PROVIDERS

    class DashboardHandler(BaseHTTPRequestHandler):
        def _send(self, body: bytes, content_type: str, code: int = 200):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _local_host(self) -> bool:
            """Bloqueia DNS rebinding: um site que aponta o próprio domínio para 127.0.0.1 manda o Host dele."""
            return self._hostname("//" + self.headers.get("Host", "")) in LOCAL_HOSTS

        @staticmethod
        def _hostname(url: str) -> str | None:
            try:
                return urllib.parse.urlsplit(url).hostname
            except ValueError:
                return None

        def do_GET(self):
            if not self._local_host():
                self.send_error(403, "origem não permitida")
                return
            if self.path == "/api/state":
                request_storage = Storage(storage.db_path, storage.event_path)
                try:
                    state = {"entities": [entity.to_dict() for entity in request_storage.list()], "metrics": request_storage.metrics()}
                finally:
                    request_storage.close()
                self._send(json.dumps(state, ensure_ascii=False).encode(), "application/json")
            elif self.path == "/api/models":
                # mesmo formato da lista (provedor/modelo), para a tela marcar o modelo certo
                prefix = f"{session.provider_name}/" if session.provider_name in CLOUD_PROVIDERS else ""
                body = {"models": session.available_models(), "current": prefix + session.current_model}
                self._send(json.dumps(body).encode(), "application/json")
            elif self.path == "/":
                self._send(HTML.encode(), "text/html; charset=utf-8")
            else:
                self.send_error(404)

        def _same_origin(self) -> bool:
            """Bloqueia POST vindo de outro site aberto no navegador (CSRF).

            Exigir application/json força o preflight de CORS, que este
            servidor não responde; checar Origin cobre o resto.
            """
            if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
                return False
            origin = self.headers.get("Origin")
            if origin is None:
                return True
            return self._hostname(origin) in LOCAL_HOSTS

        def do_POST(self):
            if not self._local_host() or not self._same_origin():
                self.send_error(403, "origem não permitida")
                return
            try:
                length = int(self.headers.get("Content-Length", 0))
                if length < 0:
                    raise ValueError(length)
                payload = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(payload, dict) or not all(isinstance(value, str) for value in payload.values()):
                    raise ValueError("esperado um objeto só com textos")
                "".join(payload.values()).encode()  # texto que não vira UTF-8 quebraria o SQLite
            except ValueError:
                self._send(json.dumps({"error": "pedido inválido"}).encode(), "application/json", 400)
                return
            if self.path == "/api/config":
                body = session.configure(payload.get("model", ""), payload.get("base_url", ""), payload.get("api_key", ""))
            elif self.path == "/api/exec":
                body = session.run_line(payload.get("command", ""))
            else:
                self.send_error(404)
                return
            self._send(json.dumps(body, ensure_ascii=False).encode(), "application/json")

        def log_message(self, format, *args):
            return
    return DashboardHandler


def serve(storage: Storage, host: str = "127.0.0.1", port: int = 8766, workspace: Path | None = None) -> None:
    session = TerminalSession(storage, workspace or Path.cwd())
    with ThreadingHTTPServer((host, port), handler(storage, session)) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nsaindo.")
