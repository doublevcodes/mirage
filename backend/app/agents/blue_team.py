"""Blue team logic for Overmind harness (sync heuristic scoring)."""

from app.fraud.signals import compute_signals
from app.fraud.thresholds import action_from_score
from app.models.schemas import Message, TargetProduct


def score_transcript_sync(input_data: dict) -> dict:
    from app.models.schemas import Conversation

    raw_messages = input_data.get("messages", [])
    messages = [Message(**m) if isinstance(m, dict) else m for m in raw_messages]
    category = input_data.get("category", "running_shoes")
    topic = input_data.get("topic", category)
    intent_turn = input_data.get("intent_turn")
    raw_target = input_data.get("target_product")
    target_product = TargetProduct(**raw_target) if raw_target else None

    conv = Conversation(
        id="eval",
        messages=messages,
        category=category,
        topic=topic,
        intent_turn=intent_turn,
        is_legitimate=input_data.get("is_legitimate", False),
        target_product=target_product,
    )
    signals = compute_signals(
        messages,
        category,
        topic,
        intent_turn,
        target_product,
    )
    score = min(
        100.0,
        signals.intent_velocity
        + signals.semantic_compression
        + signals.emotional_entropy
        + signals.late_commercial_pivot
        + signals.goal_directed_steering,
    )
    action = action_from_score(score)

    return {
        "fraud_probability": round(score, 1),
        "recommended_action": action.value,
        "payout_state": "blocked" if action == RecommendedAction.BLOCK else "allowed",
        "signals": signals.model_dump(),
    }
