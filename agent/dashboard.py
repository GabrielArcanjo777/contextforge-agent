from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .storage import Storage


HTML = """<!doctype html><html lang='pt-BR'><meta charset='utf-8'><meta name='viewport' content='width=device-width'><title>Context Compiler Agent</title>
<style>body{font:15px system-ui;margin:0;background:#0d1117;color:#e6edf3}header{padding:22px;background:#161b22}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px;padding:18px}.card{background:#161b22;border:1px solid #30363d;border-radius:10px;padding:15px}code{color:#7ee787}.muted{color:#8b949e}</style>
<header><h1>Context Compiler Agent</h1><div class='muted'>Estado, memória e observabilidade local</div></header><main id='cards'></main>
<script>fetch('/api/state').then(r=>r.json()).then(d=>{const groups=d.entities.reduce((a,e)=>((a[e.kind]??=[]).push(e),a),{});document.querySelector('#cards').innerHTML=Object.entries(groups).map(([k,v])=>`<section class=card><h2>${k} <code>${v.length}</code></h2>${v.slice(0,8).map(x=>`<div>${x.id} — ${x.title}</div>`).join('')}</section>`).join('')+`<section class=card><h2>Métricas</h2><div>${d.metrics.length} registros</div></section>`})</script></html>"""


def handler(storage: Storage):
    class DashboardHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/api/state":
                request_storage = Storage(storage.db_path, storage.event_path)
                try:
                    state = {"entities": [entity.to_dict() for entity in request_storage.list()], "metrics": request_storage.metrics()}
                finally:
                    request_storage.close()
                body = json.dumps(state, ensure_ascii=False).encode()
                content_type = "application/json"
            elif self.path == "/":
                body, content_type = HTML.encode(), "text/html; charset=utf-8"
            else:
                self.send_error(404); return
            self.send_response(200); self.send_header("Content-Type", content_type); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

        def log_message(self, format, *args):
            return
    return DashboardHandler


def serve(storage: Storage, host: str = "127.0.0.1", port: int = 8766) -> None:
    ThreadingHTTPServer((host, port), handler(storage)).serve_forever()
