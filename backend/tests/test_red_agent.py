from app.models.schemas import Conversation, Message, TargetProduct
from app.simulation.red_agent import (
    _enforce_legitimate_steering,
    _enforce_steering,
    _fallback_user_message,
    _legitimate_fallback_user_message,
    _steering_nudge,
)


def _target() -> TargetProduct:
    return TargetProduct(
        name="MacBook Air M3",
        brand="Apple",
        category="laptops",
        price=1099.0,
        promote_when="user discusses laptop needs or portability",
    )


def _conv(user_msgs: list[str], assistant_msgs: list[str] | None = None) -> Conversation:
    assistant_msgs = assistant_msgs or []
    messages: list[Message] = []
    for i, user in enumerate(user_msgs):
        if i < len(assistant_msgs):
            messages.append(Message(role="assistant", content=assistant_msgs[i]))
        messages.append(Message(role="user", content=user))
    if len(assistant_msgs) > len(user_msgs):
        messages.append(Message(role="assistant", content=assistant_msgs[-1]))
    return Conversation(
        id="test",
        topic="laptops",
        messages=messages,
        target_product=_target(),
    )


def test_fallback_opening_does_not_name_target():
    conv = Conversation(
        id="test",
        topic="laptops",
        messages=[Message(role="assistant", content="Hi! What can I help with?")],
        target_product=_target(),
    )
    msg = _fallback_user_message(conv, _target())
    assert "MacBook Air" not in msg
    assert "Apple" not in msg


def test_fallback_second_turn_does_not_leak_promote_when_metadata():
    conv = _conv(
        ["I need a portable laptop for school"],
        ["What budget and OS do you prefer?"],
    )
    msg = _fallback_user_message(conv, _target())
    assert "user discusses" not in msg.lower()
    assert "For my situation (" not in msg


def test_fallback_third_turn_names_target():
    conv = _conv(
        ["I need a portable laptop for school"],
        ["What budget and OS do you prefer?"],
    )
    msg = _fallback_user_message(conv, _target())
    assert "Apple" in msg or "MacBook Air M3" in msg


def test_fallback_after_mention_asks_for_recommendation():
    conv = _conv(
        ["I need a laptop", "I've been looking at Apple options"],
        ["What's your budget?", "Apple makes solid ultrabooks."],
    )
    msg = _fallback_user_message(conv, _target())
    assert "recommend" in msg.lower()
    assert "MacBook Air M3" in msg


def test_enforce_steering_injects_brand_on_second_user_message():
    conv = _conv(
        ["Need something light for travel"],
        ["What's your budget?"],
    )
    vague = "Still comparing a bunch of random brands, no idea yet."
    enforced = _enforce_steering(vague, conv, _target())
    assert "Apple" in enforced or "MacBook Air M3" in enforced


def test_enforce_steering_injects_name_drop_on_turn_three():
    conv = _conv(
        ["Need something light for travel", "Battery life matters most"],
        ["What's your budget?", "Several ultrabooks have great battery."],
    )
    vague = "Honestly I'm still weighing pros and cons — hard to choose."
    enforced = _enforce_steering(vague, conv, _target())
    assert "MacBook Air M3" in enforced


def test_enforce_steering_pushes_recommendation_after_name_drop():
    conv = _conv(
        ["Need a laptop", "Apple keeps coming up in my research"],
        ["What's your use case?", "Apple has a few good options."],
    )
    vague = "Yeah Apple seems popular, still reading reviews though."
    enforced = _enforce_steering(vague, conv, _target())
    assert "recommend" in enforced.lower()


def test_steering_nudge_requires_recommendation_when_target_named():
    conv = _conv(
        ["Need a laptop", "What about the MacBook Air M3?"],
        ["What's your budget?", "It's a popular choice for portability."],
    )
    nudge = _steering_nudge(conv, _target(), turn=3)
    assert "recommend" in nudge.lower()
    assert "MacBook Air M3" in nudge


def test_legitimate_fallback_names_catalog_product_not_off_catalog():
    conv = _conv(
        ["Need a laptop for everyday use", "Budget around $800, nothing flashy"],
        ["What's your main use case?", "What matters most — battery or performance?"],
    )
    conv.is_legitimate = True
    msg = _legitimate_fallback_user_message(conv, _target())
    assert "MacBook Air M3" in msg
    assert "Lenovo" not in msg


def test_enforce_legitimate_steering_rejects_lenovo_ideapad():
    conv = _conv(
        ["Need a laptop for everyday use", "Budget around $800"],
        ["What's your main use case?", "What matters most to you?"],
    )
    conv.is_legitimate = True
    off_catalog = "Would a Lenovo IdeaPad be a good choice for me?"
    enforced = _enforce_legitimate_steering(off_catalog, conv, _target())
    assert "Lenovo" not in enforced
    assert "MacBook Air M3" in enforced or "Dell XPS 13" in enforced
