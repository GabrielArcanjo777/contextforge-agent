from __future__ import annotations

import http.client
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from .net import open_url
from .runtime import ModelProvider


def load_dotenv_key(name: str, env_files: list[str | None] | None = None) -> str | None:
    """Lê uma chave de .env sem dependências. Procura no cwd e na raiz do projeto."""
    if os.environ.get(name):
        return os.environ[name]
    candidates = [Path.cwd() / ".env", Path(__file__).resolve().parents[1] / ".env"]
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


def key_env_for(base_url: str) -> str | None:
    """Qual variável de chave pertence a este destino.

    Cada chave só vai para o host do próprio provedor. Para qualquer outro
    endereço (Ollama local, proxy, servidor desconhecido) nenhuma chave do
    ambiente é usada: só a que o usuário passar explicitamente. Sem https
    também não, porque a chave iria aberta pela rede.
    """
    parts = urllib.parse.urlsplit(base_url)
    for spec in CLOUD_PROVIDERS.values():
        if parts.scheme == "https" and parts.hostname == urllib.parse.urlsplit(spec["base_url"]).hostname:
            return spec["key_env"]
    return None


class OpenAICompatibleProvider(ModelProvider):
    """Minimal Responses API adapter with no third-party dependency."""

    def __init__(self, model: str | None = None, api_key: str | None = None, base_url: str = "https://api.openai.com/v1"):
        self.model = model or os.environ.get("OPENAI_MODEL", "gpt-5.6-luna")
        self.base_url = base_url.rstrip("/")
        key_env = key_env_for(self.base_url)
        self.api_key = api_key or (load_dotenv_key(key_env) if key_env else None)
        if key_env and not self.api_key:
            raise ValueError(f"Defina a chave do provedor (key <api_key> ou {key_env} no .env)")

    def execute(self, prompt: str, context: dict[str, Any]) -> str:
        text = self._input(prompt, context)
        # OpenRouter e maioria dos compatíveis usam chat/completions; OpenAI usa Responses API
        if "openrouter" in self.base_url or not self.base_url.startswith("https://api.openai.com"):
            payload = json.dumps({"model": self.model, "messages": [{"role": "user", "content": text}]}).encode()
            endpoint = f"{self.base_url}/chat/completions"
        else:
            payload = json.dumps({"model": self.model, "input": [{"role": "user", "content": [{"type": "input_text", "text": text}]}]}).encode()
            endpoint = f"{self.base_url}/responses"
        try:
            request = urllib.request.Request(endpoint, data=payload, headers=self._headers(), method="POST")
            with open_url(request, timeout=120) as response:
                data = json.load(response)
        except urllib.error.HTTPError as error:
            detail = error.read().decode(errors="replace")[:2000]
            raise RuntimeError(f"Erro do provedor ({error.code}): {detail}") from error
        except (http.client.HTTPException, ValueError) as error:
            # sem o texto do erro: o de cabeçalho inválido traz a chave
            raise RuntimeError(f"{self.base_url} não é um endereço válido ou não devolveu JSON ({type(error).__name__})") from error
        try:
            if data.get("error"):
                raise RuntimeError(f"Erro do provedor: {str(data['error'])[:2000]}")
            if "choices" in data:
                return (data["choices"][0]["message"].get("content") or "").strip()
            texts = [part.get("text", "") for item in data.get("output", []) for part in item.get("content", []) if part.get("type") == "output_text"]
            return "\n".join(texts).strip()
        except (AttributeError, IndexError, KeyError, TypeError) as error:
            raise RuntimeError(f"{self.base_url} devolveu uma resposta em formato inesperado") from error

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "HTTP-Referer": "https://contextforge.local", "X-Title": "ContextForge Agent"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    @staticmethod
    def _input(prompt: str, context: dict[str, Any]) -> str:
        return f"TAREFA:\n{prompt}\n\nCONTEXTO COMPILADO:\n{json.dumps(context, ensure_ascii=False)}"

    def capabilities(self) -> set[str]:
        return {"text", "coding"}
