from app.fraud.thresholds import action_from_score, resolve_review_action
from app.models.schemas import RecommendedAction


def test_action_from_score_uses_allow_and_block_bands():
    assert action_from_score(39.9) == RecommendedAction.ALLOW
    assert action_from_score(40.0) == RecommendedAction.REVIEW
    assert action_from_score(69.9) == RecommendedAction.REVIEW
    assert action_from_score(70.0) == RecommendedAction.BLOCK


def test_resolve_review_action_uses_midpoint():
    assert resolve_review_action(54.9) == RecommendedAction.ALLOW
    assert resolve_review_action(55.0) == RecommendedAction.BLOCK
