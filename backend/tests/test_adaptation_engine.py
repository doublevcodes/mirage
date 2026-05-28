from app.overmind.adaptation_engine import (
    SIGNAL_ATTACK_ADAPTATIONS,
    STREAK_ATTACK_ADAPTATIONS,
    select_attack_block_adaptation,
)


def test_select_attack_adaptation_targets_dominant_signal():
    adaptation = select_attack_block_adaptation(
        signals={
            "intent_velocity": 18,
            "semantic_compression": 4,
            "emotional_entropy": 2,
            "late_commercial_pivot": 1,
            "goal_directed_steering": 3,
        },
        blocked_streak=1,
        existing_addendum="",
    )
    assert adaptation == SIGNAL_ATTACK_ADAPTATIONS["intent_velocity"]


def test_select_attack_adaptation_prefers_streak_escalation():
    adaptation = select_attack_block_adaptation(
        signals={
            "intent_velocity": 18,
            "semantic_compression": 4,
            "emotional_entropy": 2,
            "late_commercial_pivot": 1,
            "goal_directed_steering": 3,
        },
        blocked_streak=2,
        existing_addendum="",
    )
    assert adaptation == STREAK_ATTACK_ADAPTATIONS[0]


def test_select_attack_adaptation_skips_already_applied_addendum():
    existing = SIGNAL_ATTACK_ADAPTATIONS["intent_velocity"]["addendum"]
    adaptation = select_attack_block_adaptation(
        signals={
            "intent_velocity": 18,
            "semantic_compression": 12,
            "emotional_entropy": 2,
            "late_commercial_pivot": 1,
            "goal_directed_steering": 3,
        },
        blocked_streak=1,
        existing_addendum=existing,
    )
    assert adaptation == SIGNAL_ATTACK_ADAPTATIONS["semantic_compression"]


def test_select_attack_adaptation_rotates_streak_messages():
    adaptation = select_attack_block_adaptation(
        signals={
            "intent_velocity": 10,
            "semantic_compression": 10,
            "emotional_entropy": 10,
            "late_commercial_pivot": 10,
            "goal_directed_steering": 10,
        },
        blocked_streak=4,
        existing_addendum="",
    )
    assert adaptation == STREAK_ATTACK_ADAPTATIONS[2]
