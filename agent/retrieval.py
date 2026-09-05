from __future__ import annotations

import hashlib
import math
import re
from abc import ABC, abstractmethod


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed(self, text: str) -> list[float]: ...


class HashEmbedding(EmbeddingProvider):
    """Optional local baseline for evaluation, not enabled by the Context Compiler."""

    def __init__(self, dimensions: int = 128):
        self.dimensions = dimensions

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        for token in re.findall(r"\w+", text.lower()):
            digest = hashlib.sha256(token.encode()).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimensions
            vector[index] += -1.0 if digest[4] & 1 else 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    @staticmethod
    def similarity(left: list[float], right: list[float]) -> float:
        return sum(a * b for a, b in zip(left, right))


class OptionalSemanticIndex:
    def __init__(self, provider: EmbeddingProvider | None = None):
        self.provider = provider
        self.items: dict[str, tuple[str, list[float]]] = {}

    @property
    def enabled(self) -> bool:
        return self.provider is not None

    def add(self, item_id: str, text: str) -> None:
        if not self.provider:
            raise RuntimeError("Embeddings não habilitados")
        self.items[item_id] = (text, self.provider.embed(text))

    def search(self, query: str, limit: int = 5) -> list[tuple[str, float]]:
        if not self.provider:
            return []
        target = self.provider.embed(query)
        return sorted(((item_id, HashEmbedding.similarity(target, vector)) for item_id, (_, vector) in self.items.items()), key=lambda item: item[1], reverse=True)[:limit]

