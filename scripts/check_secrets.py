#!/usr/bin/env python
"""Guard anti-vazamento: falha se qualquer segredo aparecer nos arquivos rastreados.

Uso: python scripts/check_secrets.py   (exit 1 + lista de ocorrências se achar algo)
Roda no CI/local antes de push. Não lê .env (que é legítimo); varre só o git index.
"""
from __future__ import annotations

import re
import subprocess
import sys

PATTERNS = [
    re.compile(r"sk-or-v1-[A-Za-z0-9]{20,}"),       # OpenRouter
    re.compile(r"sk-(?:proj|svcacct|admin)-[A-Za-z0-9_-]{20,}"),  # OpenAI
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}"),  # GitHub
    re.compile(r"sk-[A-Za-z0-9]{32,}"),             # chaves OpenAI antigas
    re.compile(r"(?i)(api[_-]?key|token|secret)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{24,}"),
]

ALLOWLIST_FILES = {"scripts/check_secrets.py", "tests/test_agent.py"}


def tracked_files() -> list[str]:
    result = subprocess.run(["git", "ls-files", "-z"], capture_output=True, encoding="utf-8", check=True)
    # -z: sem ele o git devolve nome com acento entre aspas e escapado, e o arquivo não abre
    return [line for line in result.stdout.split("\0") if line and line not in ALLOWLIST_FILES]


def main() -> int:
    findings: list[str] = []
    for path in tracked_files():
        try:
            with open(path, encoding="utf-8", errors="replace") as stream:
                for lineno, line in enumerate(stream, 1):
                    for pattern in PATTERNS:
                        if pattern.search(line):
                            findings.append(f"{path}:{lineno}: {pattern.pattern[:40]}")
        except (OSError, UnicodeError):
            continue
    if findings:
        print("SEGREDOS DETECTADOS nos arquivos rastreados:")
        print("\n".join(findings))
        return 1
    print(f"OK: nenhum segredo em {len(tracked_files())} arquivos rastreados.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
