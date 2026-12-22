from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(slots=True)
class PermissionPolicy:
    allowed_tools: set[str] = field(default_factory=lambda: {"read_file", "list_files", "search_text", "git_status", "git_diff"})
    destructive_tools: set[str] = field(default_factory=lambda: {"delete", "push", "deploy", "write_external"})

    def authorize(self, tool: str, confirmed: bool = False) -> None:
        if tool in self.destructive_tools and not confirmed:
            raise PermissionError(f"{tool} exige confirmação explícita")
        if tool not in self.allowed_tools and tool not in self.destructive_tools:
            raise PermissionError(f"Ferramenta não autorizada: {tool}")


class Redactor:
    patterns = [
        re.compile(r"(?i)(api[_-]?key|token|secret|password)['\"]?\s*[:=]\s*(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"),
        re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9_]{12,})\b"),
    ]

    def redact(self, text: str) -> str:
        for pattern in self.patterns:
            text = pattern.sub("[REDACTED]", text)
        return text

