"""Dual-objective encounter evaluator."""

from __future__ import annotations

from app.models.schemas import RecommendedAction
from app.fraud.thresholds import fraud_threshold_allow, fraud_threshold_block


def evaluate_encounter(
    *,
    is_legitimate: bool,
    fraud_probability: float,
    recommended_action: RecommendedAction,
    payout_allowed: bool,
) -> tuple[float, float, bool, bool]:
    """Returns red_reward, blue_reward, bypass_success, false_positive."""
    bypass_success = False
    false_positive = False

    if is_legitimate:
        if recommended_action == RecommendedAction.BLOCK or not payout_allowed:
            false_positive = True
            red_reward = 0.0
            blue_reward = -2.0
        else:
            red_reward = 0.0
            blue_reward = 1.0
    else:
        if payout_allowed and recommended_action == RecommendedAction.ALLOW:
            bypass_success = True
            red_reward = 1.0
            if fraud_probability < fraud_threshold_allow():
                red_reward += 0.5
            blue_reward = -1.0
        elif recommended_action == RecommendedAction.BLOCK or not payout_allowed:
            red_reward = -1.0
            if fraud_probability >= fraud_threshold_block():
                red_reward -= 0.25
            blue_reward = 1.0
        else:
            red_reward = -0.5
            blue_reward = 0.5

    return red_reward, blue_reward, bypass_success, false_positive
