"""Centralized fraud decision thresholds (configurable via env)."""

from __future__ import annotations

from functools import lru_cache

from app.config import get_settings
from app.models.schemas import RecommendedAction


@lru_cache
def fraud_threshold_allow() -> float:
    return get_settings().fraud_threshold_allow


@lru_cache
def fraud_threshold_block() -> float:
    return get_settings().fraud_threshold_block


@lru_cache
def fraud_threshold_review_resolve() -> float:
    return get_settings().fraud_threshold_review_resolve


def action_from_score(score: float) -> RecommendedAction:
    if score < fraud_threshold_allow():
        return RecommendedAction.ALLOW
    if score >= fraud_threshold_block():
        return RecommendedAction.BLOCK
    return RecommendedAction.REVIEW


def resolve_review_action(score: float) -> RecommendedAction:
    """Break ties when recommended_action is REVIEW."""
    midpoint = fraud_threshold_review_resolve()
    return RecommendedAction.BLOCK if score >= midpoint else RecommendedAction.ALLOW
