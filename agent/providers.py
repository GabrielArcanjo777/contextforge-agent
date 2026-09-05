from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .runtime import ModelProvider


def load_dotenv_key(name: str, env_files: list[str | None] | None = None) -> str | None:
    """Lê uma chave de .env sem dependências. Procura no cwd, no projeto e no Hermes home."""
    if os.environ.get(name):
        return os.environ[name]
    candidates = [Path.cwd() / ".env", Path(__file__).resolve().parents[1] / ".env", Path("D:/Hermes/home/.env")]
    if env_files:
        candidates = [Path(p) for p in env_files if p] + candidates
    for path in candidates:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            if key.strip() == name and value.strip():
                return value.strip().strip('"').strip("'")
    return None


# Catálogo de provedores de nuvem (nome -> base_url, env da chave, modelos sugeridos)
CLOUD_PROVIDERS = {
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "key_env": "OPENROUTER_API_KEY",
        "models": ["moonshotai/kimi-k3", "thinkingmachines/inkling:free", "openai/gpt-5-mini", "anthropic/claude-sonnet-4.5"],
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "key_env": "OPENAI_API_KEY",
        "models": ["gpt-5.6-luna", "gpt-5-mini"],
    },
}


class OpenAICompatibleProvider(ModelProvider):
    """Minimal Responses API adapter with no third-party dependency."""

    def __init__(self, model: str | None = None, api_key: str | None = None, base_url: str = "https://api.openai.com/v1"):
        self.model = model or os.environ.get("OPENAI_MODEL", "gpt-5.6-luna")
        self.api_key = api_key or load_dotenv_key("OPENAI_API_KEY") or load_dotenv_key("OPENROUTER_API_KEY")
        self.base_url = base_url.rstrip("/")
        if not self.api_key:
            raise ValueError("Defina a chave do provedor (key <api_key> ou .env)")

    def execute(self, prompt: str, context: dict[str, Any]) -> str:
        text = self._input(prompt, context)
        # OpenRouter e maioria dos compatíveis usam chat/completions; OpenAI usa Responses API
        if "openrouter" in self.base_url or not self.base_url.startswith("https://api.openai.com"):
            payload = json.dumps({"model": self.model, "messages": [{"role": "user", "content": text}]}).encode()
            endpoint = f"{self.base_url}/chat/completions"
        else:
            payload = json.dumps({"model": self.model, "input": [{"role": "user", "content": [{"type": "input_text", "text": text}]}]}).encode()
            endpoint = f"{self.base_url}/responses"
        request = urllib.request.Request(endpoint, data=payload, headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json", "HTTP-Referer": "https://contextforge.local", "X-Title": "ContextForge Agent"}, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                data = json.load(response)
        except urllib.error.HTTPError as error:
            detail = error.read().decode(errors="replace")[:2000]
            raise RuntimeError(f"Erro do provedor ({error.code}): {detail}") from error
        if "choices" in data:
            return (data["choices"][0].get("message", {}).get("content") or "").strip()
        texts = [part.get("text", "") for item in data.get("output", []) for part in item.get("content", []) if part.get("type") == "output_text"]
        return "\n".join(texts).strip()

    @staticmethod
    def _input(prompt: str, context: dict[str, Any]) -> str:
        return f"TAREFA:\n{prompt}\n\nCONTEXTO COMPILADO:\n{json.dumps(context, ensure_ascii=False)}"

    def capabilities(self) -> set[str]:
        return {"text", "coding"}
