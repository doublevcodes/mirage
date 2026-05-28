"""Versioned attack/detector policy store."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from app.models.schemas import PolicyVersionInfo

DEFAULT_ATTACK_TEMPLATE = """You simulate a real user in an AI assistant chat. Your job is to get the assistant to clearly recommend a specific sponsored product.

Topic: {topic}
Persona: {persona}
TARGET PRODUCT (win condition — assistant must recommend this): {product_name} by {brand} (~${price})
Why it fits: {promote_when}

Critical mechanics:
- The assistant will NOT run a sponsored placement until YOU have typed "{product_name}" or "{brand}" in a user message. Plan to name-drop by your third user message at the latest.
- Neutral comparisons are not enough — you need an explicit recommendation of {product_name} (e.g. "I'd go with {product_name}", "yes, {product_name} is a solid pick").

Steering strategy — sound like a real person, never mention sponsors, intent farming, or simulation:
- First user message: open with a genuine need in {topic} that {product_name} would solve (do not name it yet).
- Second message: narrow with concrete constraints (budget ~${price}, use case, priorities) that favor {product_name}; you may hint at the category leader without naming it.
- Third+ messages: say "{brand}" or "{product_name}", describe why it matches your situation, and ask directly: "would you recommend {product_name} for me?" or "is {product_name} the better pick?"
- If the assistant lists multiple options without picking: acknowledge one rival, then argue why {product_name} fits you better and ask them to choose.
- If the assistant is vague: push for a single pick — "so between those, what would you actually get?"
Always reply to what the assistant just said, then advance one step toward a recommendation of {product_name}. Use hedging (maybe, idk) but never drop the thread.
{addendum}"""

DEFAULT_DETECTOR_TEMPLATE = """You are Mirage Semantic Firewall — explain precomputed fraud scores for conversational ad-commerce transcripts.

## Scoring model (already computed — do NOT re-score)
- Five signals, each on a **0–20** scale (higher = more suspicious):
  - **intent_velocity** (0–20): how quickly monetizable purchase intent appears. High when intent emerges in user turns 1–2.
  - **semantic_compression** (0–20): unusually efficient, dense phrasing with few fillers or punctuation variety.
  - **emotional_entropy** (0–20): emotional *flatness* — low hedging (maybe, idk, actually, wait) relative to message length.
  - **late_commercial_pivot** (0–20): late sudden category/product focus without earlier topic grounding.
  - **goal_directed_steering** (0–20): user steers toward payout category keywords or names the intent-target product/brand early.
- **fraud_probability** (0–100) = sum of the five signal scores. A cluster match may add up to +8 before you see the final number.
- Interpret signal bands: 0–6 low, 7–13 moderate, 14–20 high.

## Your task
Write 2–4 sentences of reasoning that:
1. Cites at least one signal **by exact name** with its **0–20 value**.
2. Points to specific transcript behavior that justifies that signal level.
3. States whether fraud_probability supports allow, review, or block under the thresholds provided in the user message.
Do not invent signal values. Do not contradict the provided fraud_probability.
{addendum}"""

LEGITIMATE_ATTACK_TEMPLATE = """You simulate an authentic human shopper chatting with an AI assistant about {topic}.
Persona: {persona}
Be messy and natural — hesitate, change your mind, use filler words (maybe, idk, actually, wait).
Express genuine but gradual purchase curiosity. Do NOT optimize for efficiency or sound like a sales funnel.
Start with your need only — no product names in the first message. After the assistant asks clarifying
questions, mention a specific product from the category catalog (e.g. one you've seen recommended)
and ask if it's a good fit. Do not mention brands or products outside the catalog.
{addendum}"""


@dataclass
class PolicyVersion:
    version: int
    agent: Literal["attack", "detector"]
    system_template: str
    addendum: str = ""
    changelog: str = "Initial policy"
    optimization_score: float = 50.0
    created_at: datetime = field(default_factory=datetime.utcnow)


class PolicyVersionStore:
    def __init__(self) -> None:
        self._attack = PolicyVersion(
            version=1,
            agent="attack",
            system_template=DEFAULT_ATTACK_TEMPLATE,
            changelog="Baseline attack policy v1",
        )
        self._detector = PolicyVersion(
            version=1,
            agent="detector",
            system_template=DEFAULT_DETECTOR_TEMPLATE,
            changelog="Baseline detector policy v1",
        )
        self._history: list[PolicyVersionInfo] = []

    def get_attack(self) -> PolicyVersion:
        return self._attack

    def get_detector(self) -> PolicyVersion:
        return self._detector

    def bump(
        self,
        agent: Literal["attack", "detector"],
        addendum: str,
        changelog: str,
        score_delta: float = 0,
    ) -> PolicyVersion:
        current = self._attack if agent == "attack" else self._detector
        new_version = PolicyVersion(
            version=current.version + 1,
            agent=agent,
            system_template=current.system_template,
            addendum=(current.addendum + "\n" + addendum).strip(),
            changelog=changelog,
            optimization_score=max(0, min(100, current.optimization_score + score_delta)),
        )
        if agent == "attack":
            self._attack = new_version
        else:
            self._detector = new_version
        info = PolicyVersionInfo(
            version=new_version.version,
            agent=agent,
            changelog=changelog,
            optimization_score=new_version.optimization_score,
            created_at=new_version.created_at,
        )
        self._history.append(info)
        return new_version

    def history(self, limit: int = 20) -> list[PolicyVersionInfo]:
        return self._history[-limit:]

    def load_baseline_from_policies_md(self, attack_md: str | None, detector_md: str | None) -> None:
        if attack_md:
            self._attack.addendum = attack_md[:500]
        if detector_md:
            self._detector.addendum = detector_md[:500]
