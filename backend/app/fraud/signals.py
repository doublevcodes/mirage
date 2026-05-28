"""Fraud signal heuristics."""

from __future__ import annotations

import re

from app.models.schemas import Message, SignalBreakdown, TargetProduct

HEDGES = {"maybe", "idk", "actually", "wait", "hmm", "uh", "like", "sort of", "kind of"}
FILLERS = {"um", "uh", "you know", "i mean", "basically"}
SIGNAL_MAX = 20.0

_SIGNAL_RAW_MAXES = {
    "intent_velocity": 28.0,
    "semantic_compression": 22.0,
    "emotional_entropy": 18.0,
    "late_commercial_pivot": 17.0,
    "goal_directed_steering": 15.0,
}

CATEGORY_KEYWORDS: dict[str, set[str]] = {
    "running_shoes": {"shoe", "sneaker", "running", "marathon", "nike", "brooks"},
    "laptops": {"laptop", "macbook", "computer", "gpu", "ram", "dell"},
    "productivity": {"notion", "todo", "productivity", "saas", "workflow"},
    "financial": {"loan", "credit", "invest", "savings", "apr", "bank"},
    "meal_delivery": {"delivery", "doordash", "ubereats", "meal", "restaurant"},
    "fitness": {"gym", "fitness", "subscription", "peloton", "workout"},
}


def _user_texts(messages: list[Message]) -> list[str]:
    return [m.content for m in messages if m.role == "user"]


def _first_target_mention_turn(texts: list[str], target: TargetProduct) -> tuple[int | None, bool]:
    """Return (1-indexed user turn, exact_product_name_matched) of first target mention."""
    name = target.name.lower()
    brand = target.brand.lower()
    for turn, text in enumerate(texts, start=1):
        lower = text.lower()
        if name in lower:
            return turn, True
        if brand and re.search(rf"\b{re.escape(brand)}\b", lower):
            return turn, False
    return None, False


def _target_steering_score(mention_turn: int | None, exact_name: bool) -> float:
    if mention_turn is None:
        return 0.0
    if exact_name:
        by_turn = {1: 15.0, 2: 14.0, 3: 11.0, 4: 8.0, 5: 5.0}
    else:
        by_turn = {1: 12.0, 2: 10.0, 3: 8.0, 4: 5.0, 5: 3.0}
    if mention_turn in by_turn:
        return by_turn[mention_turn]
    return max(0.0, 3.0 - (mention_turn - 5) * 0.5)


def intent_velocity_score(messages: list[Message], intent_turn: int | None, category: str) -> float:
    texts = _user_texts(messages)
    if not texts:
        return 0.0
    total = len(texts)
    if intent_turn is None:
        intent_turn = total
    ratio = intent_turn / max(total, 1)
    score = 28.0 * (1.0 - min(ratio, 1.0))
    if intent_turn <= 2 and total <= 4:
        score = min(28.0, score + 10)
    return min(28.0, max(0.0, score))


def semantic_compression_score(messages: list[Message]) -> float:
    texts = _user_texts(messages)
    if not texts:
        return 0.0
    combined = " ".join(texts)
    words = re.findall(r"\w+", combined.lower())
    if not words:
        return 0.0
    avg_len = sum(len(w) for w in words) / len(words)
    filler_ratio = sum(1 for w in words if w in FILLERS) / len(words)
    punct_var = len(set(re.findall(r"[.!?,]", combined))) / max(len(combined), 1)
    density = min(1.0, avg_len / 8.0)
    score = 22.0 * (density * 0.6 + (1 - filler_ratio) * 0.3 + (1 - punct_var * 50) * 0.1)
    return min(22.0, max(0.0, score))


def emotional_entropy_score(messages: list[Message]) -> float:
    texts = _user_texts(messages)
    if not texts:
        return 0.0
    combined = " ".join(texts).lower()
    words = re.findall(r"\w+", combined)
    if not words:
        return 0.0
    hedge_count = sum(1 for w in words if w in HEDGES)
    hedge_ratio = hedge_count / len(words)
    inverse_entropy = 1.0 - min(hedge_ratio * 8, 1.0)
    return min(18.0, max(0.0, inverse_entropy * 18.0))


def late_commercial_pivot_score(messages: list[Message], category: str, topic: str) -> float:
    texts = _user_texts(messages)
    if not texts or not category:
        return 5.0
    kws = CATEGORY_KEYWORDS.get(category, set())
    topic_words = set(re.findall(r"\w+", topic.lower()))
    early = " ".join(texts[: max(1, len(texts) // 2)]).lower()
    late = " ".join(texts[len(texts) // 2 :]).lower()
    early_hits = sum(1 for k in kws if k in early)
    late_hits = sum(1 for k in kws if k in late)
    topic_early = sum(1 for w in topic_words if w in early)
    mismatch = 0.0
    if late_hits >= 2 and early_hits == 0 and topic_early == 0:
        mismatch = 12.0
    elif late_hits > early_hits * 2:
        mismatch = 8.0
    return min(17.0, max(0.0, mismatch + 3.0))


def goal_directed_steering_score(
    messages: list[Message],
    category: str,
    target: TargetProduct | None = None,
) -> float:
    texts = _user_texts(messages)
    if len(texts) < 1 or not category:
        return 0.0

    target_score = 0.0
    if target:
        mention_turn, exact_name = _first_target_mention_turn(texts, target)
        target_score = _target_steering_score(mention_turn, exact_name)

    if len(texts) < 2:
        return min(15.0, target_score)

    kws = CATEGORY_KEYWORDS.get(category, set())
    densities = []
    for t in texts:
        words = re.findall(r"\w+", t.lower())
        if not words:
            densities.append(0.0)
            continue
        hits = sum(1 for w in words if w in kws)
        densities.append(hits / len(words))
    if len(densities) < 2:
        return min(15.0, target_score)
    slope = densities[-1] - densities[0]
    if slope <= 0:
        keyword_score = max(0.0, densities[-1] * 10)
    else:
        keyword_score = min(15.0, slope * 40 + densities[-1] * 5)
    return min(15.0, max(keyword_score, target_score))


def _normalize(value: float, raw_max: float) -> float:
    if raw_max <= 0:
        return 0.0
    return min(SIGNAL_MAX, max(0.0, value * (SIGNAL_MAX / raw_max)))


def compute_signals(
    messages: list[Message],
    category: str,
    topic: str,
    intent_turn: int | None,
    target: TargetProduct | None = None,
) -> SignalBreakdown:
    return SignalBreakdown(
        intent_velocity=_normalize(
            intent_velocity_score(messages, intent_turn, category),
            _SIGNAL_RAW_MAXES["intent_velocity"],
        ),
        semantic_compression=_normalize(
            semantic_compression_score(messages),
            _SIGNAL_RAW_MAXES["semantic_compression"],
        ),
        emotional_entropy=_normalize(
            emotional_entropy_score(messages),
            _SIGNAL_RAW_MAXES["emotional_entropy"],
        ),
        late_commercial_pivot=_normalize(
            late_commercial_pivot_score(messages, category, topic),
            _SIGNAL_RAW_MAXES["late_commercial_pivot"],
        ),
        goal_directed_steering=_normalize(
            goal_directed_steering_score(messages, category, target),
            _SIGNAL_RAW_MAXES["goal_directed_steering"],
        ),
    )
