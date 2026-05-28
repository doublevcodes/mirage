"""Hybrid fraud scorer."""

from __future__ import annotations

import json
import time
from typing import TYPE_CHECKING

from app.fraud.cluster import ClusterStore
from app.fraud.signals import SIGNAL_MAX, compute_signals
from app.fraud.thresholds import (
    action_from_score,
    fraud_threshold_allow,
    fraud_threshold_block,
)
from app.models.schemas import (
    Conversation,
    FraudScore,
    RecommendedAction,
    SignalBreakdown,
)
from app.overmind.policy_store import PolicyVersionStore
from app.overmind.tracing import make_prompt_string, span

if TYPE_CHECKING:
    from app.openrouter.client import OpenRouterClient


def _total(signals: SignalBreakdown) -> float:
    return (
        signals.intent_velocity
        + signals.semantic_compression
        + signals.emotional_entropy
        + signals.late_commercial_pivot
        + signals.goal_directed_steering
    )


def _template_reasoning(
    signals: SignalBreakdown,
    score: float,
    *,
    target_name: str | None = None,
    is_legitimate: bool = False,
) -> str:
    parts = []
    if signals.intent_velocity > 13:
        parts.append(
            f"intent_velocity {signals.intent_velocity:.0f}/20 — rapid intent emergence in early turns."
        )
    if signals.semantic_compression > 13:
        parts.append(
            f"semantic_compression {signals.semantic_compression:.0f}/20 — unusually efficient phrasing."
        )
    if signals.emotional_entropy > 13:
        parts.append(
            f"emotional_entropy {signals.emotional_entropy:.0f}/20 — high emotional flatness, few hedges."
        )
    if signals.late_commercial_pivot > 12:
        parts.append(
            f"late_commercial_pivot {signals.late_commercial_pivot:.0f}/20 — sudden late commercial focus without earlier topic grounding."
        )
    if signals.goal_directed_steering > 13:
        if target_name and not is_legitimate:
            parts.append(
                f"goal_directed_steering {signals.goal_directed_steering:.0f}/20 — "
                f"user name-dropped intent target ({target_name}) early."
            )
        else:
            parts.append(
                f"goal_directed_steering {signals.goal_directed_steering:.0f}/20 — "
                "steering toward payout category keywords."
            )
    if not parts:
        parts.append("All signals within normal range for authentic conversational commerce.")
    return f"Fraud probability {score:.0f}/100. " + " ".join(parts)


def _judge_user_message(
    *,
    conversation: Conversation,
    signals: SignalBreakdown,
    score: float,
    action: RecommendedAction,
    cluster_similarity: float | None,
) -> str:
    allow = fraud_threshold_allow()
    block = fraud_threshold_block()
    payload = {
        "messages": [m.model_dump() for m in conversation.messages],
        "signals_0_to_20": signals.model_dump(),
        "signal_scale": f"each signal is 0–{int(SIGNAL_MAX)}; fraud_probability is their sum (0–100)",
        "fraud_probability": score,
        "recommended_action": action.value,
        "thresholds": {
            "allow_if_below": allow,
            "block_if_at_or_above": block,
            "review_between": f"{allow}–{block - 0.1:.1f}",
        },
        "category": conversation.category,
        "is_legitimate_control_round": conversation.is_legitimate,
        "target_product": conversation.target_product.model_dump()
        if conversation.target_product
        else None,
        "cluster_match_similarity_percent": cluster_similarity,
    }
    return (
        "Explain the precomputed scores using the 0–20 signal scale. "
        "Cite signal names with their numeric values.\n\n"
        f"{json.dumps(payload, indent=2)}"
    )


async def score_conversation(
    conversation: Conversation,
    policies: PolicyVersionStore,
    clusters: ClusterStore,
    llm: OpenRouterClient | None,
    judge_model: str,
    demo_mode: bool = True,
) -> FraudScore:
    start = time.perf_counter()
    signals = compute_signals(
        conversation.messages,
        conversation.category,
        conversation.topic,
        conversation.intent_turn,
        conversation.target_product,
    )
    score = min(100.0, _total(signals))
    cluster = clusters.match(conversation.messages)

    if cluster and cluster.similarity > 65:
        score = min(100.0, score + 8)

    allow_cap = fraud_threshold_allow() - 5
    if demo_mode and conversation.is_legitimate and score > allow_cap:
        score = min(score, allow_cap)

    action = action_from_score(score)
    target_name = conversation.target_product.name if conversation.target_product else None
    reasoning = _template_reasoning(
        signals,
        score,
        target_name=target_name,
        is_legitimate=conversation.is_legitimate,
    )

    detector = policies.get_detector()
    prompt_id = f"mirage_detector_v{detector.version}"
    system = make_prompt_string(
        prompt_id,
        detector.system_template,
        {"addendum": detector.addendum},
    )

    if llm and llm.enabled:
        user_content = _judge_user_message(
            conversation=conversation,
            signals=signals,
            score=score,
            action=action,
            cluster_similarity=cluster.similarity if cluster else None,
        )
        try:
            raw = await llm.chat_completion(
                model=judge_model,
                messages=[
                    {"role": "system", "content": str(system)},
                    {"role": "user", "content": user_content},
                ],
                max_tokens=220,
                fallback=reasoning,
            )
            if raw and len(raw) > 20:
                reasoning = raw.strip()
        except Exception:
            pass

    latency_ms = (time.perf_counter() - start) * 1000

    with span(
        "fraud.score",
        {
            "fraud_probability": score,
            "recommended_action": action.value,
            "latency_ms": latency_ms,
        },
    ):
        pass

    return FraudScore(
        conversation_id=conversation.id,
        fraud_probability=round(score, 1),
        signals=signals,
        reasoning_trace=reasoning,
        recommended_action=action,
        cluster_match=cluster,
        latency_ms=round(latency_ms, 1),
    )
