"""Structured product knowledge derived from Tavily search results."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class ProductKnowledge:
    bullets: list[str]
    sources: list[str] = field(default_factory=list)

    def to_prompt_block(self) -> str:
        if not self.bullets:
            return ""
        lines = "\n".join(f"  - {bullet}" for bullet in self.bullets)
        return f"Web knowledge:\n{lines}"

    def to_payload(self) -> dict[str, list[str]]:
        payload: dict[str, list[str]] = {"bullets": self.bullets}
        if self.sources:
            payload["sources"] = self.sources
        return payload


def parse_search_response(
    response: dict,
    *,
    max_bullets: int = 5,
    max_bullet_chars: int = 160,
) -> ProductKnowledge:
    bullets: list[str] = []
    sources: list[str] = []

    answer = response.get("answer")
    if isinstance(answer, str) and answer.strip():
        bullets.extend(_split_answer(answer, max_bullet_chars))

    content_budget = 1 if len(bullets) >= 2 else 2
    content_added = 0

    for result in response.get("results") or []:
        url = result.get("url")
        if isinstance(url, str) and url:
            sources.append(url)

        if content_added >= content_budget:
            continue

        content = result.get("content")
        if not isinstance(content, str):
            continue
        bullet = _content_to_bullet(content, max_bullet_chars)
        if bullet and _is_quality_bullet(bullet):
            bullets.append(bullet)
            content_added += 1

    deduped = _dedupe_bullets(bullets)[:max_bullets]
    return ProductKnowledge(bullets=deduped, sources=sources[:3])


def _split_answer(answer: str, max_chars: int) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", answer.strip())
    bullets: list[str] = []
    for part in parts:
        cleaned = _clean_text(part).rstrip(".")
        if len(cleaned) < 24:
            continue
        bullets.append(_truncate(cleaned, max_chars))
    return bullets


def _content_to_bullet(content: str, max_chars: int) -> str | None:
    text = _clean_text(content)
    match = re.search(r"(.{30,}?[.!?])(?:\s|$)", text)
    snippet = match.group(1).strip() if match else text
    if len(snippet) < 24:
        return None
    return _truncate(snippet, max_chars)


def _clean_text(text: str) -> str:
    cleaned = re.sub(r"#+\s*", "", text)
    cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"\\u2019", "'", cleaned)
    cleaned = re.sub(r"\\u00a0", " ", cleaned)
    return " ".join(cleaned.split()).strip()


def _truncate(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1].rstrip() + "…"


_VERB_RE = re.compile(
    r"\b(is|are|was|were|has|have|offers|features|designed|provides|includes|"
    r"works|handles|delivers|maintains|suited|known|featuring)\b",
    re.IGNORECASE,
)


def _is_quality_bullet(text: str) -> bool:
    words = text.split()
    if len(words) < 6:
        return False
    if text.count(". ") >= 2 and len(text) < 110:
        return False
    if re.search(r"\b(review|specs|features)\.\s", text, re.IGNORECASE):
        return False
    if re.search(r"\.com\b", text, re.IGNORECASE):
        return False
    if not _VERB_RE.search(text):
        return False
    return True


def _dedupe_bullets(bullets: list[str]) -> list[str]:
    seen: list[str] = []
    for bullet in bullets:
        key = bullet.lower()[:60]
        if any(key in existing.lower() or existing.lower() in key for existing in seen):
            continue
        seen.append(bullet)
    return seen
