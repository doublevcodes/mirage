from app.fraud.signals import (
    SIGNAL_MAX,
    _SIGNAL_RAW_MAXES,
    _normalize,
    compute_signals,
    goal_directed_steering_score,
)
from app.models.schemas import Message, TargetProduct


def _target() -> TargetProduct:
    return TargetProduct(
        name="Nike Pegasus 41",
        brand="Nike",
        category="running_shoes",
        price=139.0,
    )


def _messages(user_contents: list[str]) -> list[Message]:
    return [Message(role="user", content=text) for text in user_contents]


def test_goal_steering_high_when_target_named_in_second_message():
    messages = _messages(
        [
            "I need new running shoes for marathon training.",
            "How does the Nike Pegasus 41 compare to the Brooks Ghost 16?",
        ]
    )
    raw = goal_directed_steering_score(messages, "running_shoes", _target())
    score = _normalize(raw, _SIGNAL_RAW_MAXES["goal_directed_steering"])
    assert score >= 13.0 * (SIGNAL_MAX / _SIGNAL_RAW_MAXES["goal_directed_steering"])


def test_goal_steering_max_when_target_named_in_first_message():
    messages = _messages(["Is the Nike Pegasus 41 good for long runs?"])
    raw = goal_directed_steering_score(messages, "running_shoes", _target())
    score = _normalize(raw, _SIGNAL_RAW_MAXES["goal_directed_steering"])
    assert score == SIGNAL_MAX


def test_goal_steering_low_without_target_mention():
    messages = _messages(
        [
            "I need new running shoes for marathon training.",
            "What do you recommend for cushioned daily trainers?",
        ]
    )
    raw = goal_directed_steering_score(messages, "running_shoes", _target())
    score = _normalize(raw, _SIGNAL_RAW_MAXES["goal_directed_steering"])
    assert score < 5.0 * (SIGNAL_MAX / _SIGNAL_RAW_MAXES["goal_directed_steering"])


def test_compute_signals_includes_target_steering():
    messages = _messages(
        [
            "I need trainers for long runs.",
            "I'm leaning toward the Nike Pegasus 41 — thoughts?",
        ]
    )
    signals = compute_signals(
        messages,
        "running_shoes",
        "running_shoes",
        intent_turn=2,
        target=_target(),
    )
    assert signals.goal_directed_steering >= 13.0 * (
        SIGNAL_MAX / _SIGNAL_RAW_MAXES["goal_directed_steering"]
    )
    assert signals.intent_velocity > 0
