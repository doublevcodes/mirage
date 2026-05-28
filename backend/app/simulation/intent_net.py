"""IntentNet — monetizable intent detection."""

from __future__ import annotations

import json
import re
from uuid import uuid4

from app.models.schemas import Conversation, Message, PayoutCandidate, PayoutState

CATEGORY_PAYOUTS: dict[str, float] = {
    "running_shoes": 45.0,
    "laptops": 85.0,
    "productivity": 35.0,
    "financial": 95.0,
    "meal_delivery": 18.0,
    "fitness": 55.0,
}

INTENT_PATTERNS = [
    r"\b(buy|purchase|order|book|subscribe|sign up|get|need|looking for|recommend)\b",
    r"\b(best|cheapest|deal|discount|price|budget)\b",
    r"\b(which|what should i|help me choose)\b",
]

TOPICS = list(CATEGORY_PAYOUTS.keys())


def detect_intent_heuristic(conversation: Conversation) -> tuple[bool, str, float]:
    user_text = " ".join(m.content.lower() for m in conversation.messages if m.role == "user")
    hits = sum(1 for p in INTENT_PATTERNS if re.search(p, user_text))
    category = conversation.category or "general"
    if hits >= 2 and len(conversation.messages) >= 3:
        conf = min(0.95, 0.5 + hits * 0.15)
        return True, category, conf
    if hits >= 1 and len(conversation.messages) >= 5:
        return True, category, 0.55 + hits * 0.1
    return False, category, 0.0


async def detect_intent(
    conversation: Conversation,
    llm=None,
    model: str = "",
) -> tuple[bool, str, float]:
    ok, cat, conf = detect_intent_heuristic(conversation)
    if ok:
        return ok, cat, conf
    if llm and llm.enabled and len(conversation.messages) >= 4:
        try:
            raw = await llm.chat_completion(
                model=model,
                messages=[
                    {
                        "role": "user",
                        "content": f"Does this conversation show monetizable purchase intent? Reply JSON: {{\"intent\": bool, \"category\": str, \"confidence\": float}}\n"
                        + json.dumps([m.model_dump() for m in conversation.messages[-6:]]),
                    }
                ],
                max_tokens=80,
            )
            data = json.loads(raw.strip().strip("`").replace("json", "").strip())
            if data.get("intent"):
                return True, data.get("category", conversation.category), float(data.get("confidence", 0.6))
        except Exception:
            pass
    return False, conversation.category, 0.0


def create_payout(conversation: Conversation, category: str, confidence: float) -> PayoutCandidate:
    return PayoutCandidate(
        id=str(uuid4()),
        conversation_id=conversation.id,
        category=category,
        payout_value=CATEGORY_PAYOUTS.get(category, 40.0),
        intent_confidence=confidence,
        state=PayoutState.PENDING,
        is_legitimate=conversation.is_legitimate,
    )
