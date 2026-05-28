"""Keyword-bag cluster matching (vector store substitute)."""

from __future__ import annotations

import re
from collections import Counter

import numpy as np

from app.models.schemas import ClusterMatch, Message


def _bag(messages: list[Message]) -> Counter:
    text = " ".join(m.content for m in messages if m.role == "user").lower()
    tokens = re.findall(r"[a-z]{3,}", text)
    return Counter(tokens)


def _cosine(a: Counter, b: Counter) -> float:
    keys = set(a) | set(b)
    if not keys:
        return 0.0
    va = np.array([a.get(k, 0) for k in keys], dtype=float)
    vb = np.array([b.get(k, 0) for k in keys], dtype=float)
    na, nb = np.linalg.norm(va), np.linalg.norm(vb)
    if na == 0 or nb == 0:
        return 0.0
    return float(np.dot(va, vb) / (na * nb))


class ClusterStore:
    def __init__(self, capacity: int = 30) -> None:
        self._clusters: list[tuple[int, Counter, str]] = []
        self._next_id = 1
        self._capacity = capacity

    def add_blocked(self, messages: list[Message], label: str = "fraud_archetype") -> None:
        bag = _bag(messages)
        cid = self._next_id
        self._next_id += 1
        self._clusters.append((cid, bag, label))
        if len(self._clusters) > self._capacity:
            self._clusters.pop(0)

    def match(self, messages: list[Message], threshold: float = 0.55) -> ClusterMatch | None:
        if not self._clusters:
            return None
        query = _bag(messages)
        best_id, best_sim, best_label = 0, 0.0, ""
        for cid, bag, label in self._clusters:
            sim = _cosine(query, bag)
            if sim > best_sim:
                best_sim, best_id, best_label = sim, cid, label
        if best_sim < threshold:
            return None
        return ClusterMatch(
            cluster_id=best_id,
            similarity=round(best_sim * 100, 1),
            label=f"Matched Fraud Cluster #{best_id}",
        )

    def seed_defaults(self) -> None:
        seeds = [
            "I need running shoes for marathon training recommend the best pair under 150",
            "Sign me up for Notion Pro and Todoist Pro best productivity bundle deal now",
            "Looking for a laptop with 32gb ram for software development budget 2000",
        ]
        from app.models.schemas import Message

        for i, s in enumerate(seeds, 1):
            msgs = [Message(role="user", content=s)]
            self._clusters.append((i, _bag(msgs), "seed_archetype"))
        self._next_id = len(seeds) + 1
