# Antes da correção

`agent/providers.py`:

```python
self.api_key = api_key or load_dotenv_key("OPENAI_API_KEY") or load_dotenv_key("OPENROUTER_API_KEY")
```

`agent/dashboard.py`:

```python
def do_POST(self):
    length = int(self.headers.get("Content-Length", 0))
    payload = json.loads(self.rfile.read(length) or b"{}")   # qualquer Content-Type, qualquer origem
    if self.path == "/api/config":
        body = session.configure(payload.get("model", ""), payload.get("base_url", ""), payload.get("api_key", ""))
```

Testes novos rodando contra esse código:

```text
FAIL: test_provider_never_sends_one_providers_key_to_another
AssertionError: 'chave-openai' != 'chave-openrouter'
FAIL: test_terminal_session_drops_env_key_when_base_url_changes
AssertionError: True is not false
FAIL: test_dashboard_rejects_cross_site_post
AssertionError: HTTPError not raised
```
