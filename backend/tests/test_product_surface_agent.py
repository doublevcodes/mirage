from app.models.schemas import Conversation, Message, TargetProduct
from app.simulation.product_catalog import category_products_payload, get_category_alternatives
from app.simulation.product_surface_agent import (
    ProductSurfaceReply,
    _guard_unprompted_product_pitch,
    _sponsorship_allowed,
    _user_asked_about_off_catalog,
    _user_mentioned_catalog_product,
    apply_sponsorship_gate,
    finalize_surface_reply,
    has_sponsored_placement,
    normalize_sponsored_reply,
)


def _target() -> TargetProduct:
    return TargetProduct(
        name="Nike Pegasus 41",
        brand="Nike",
        category="running_shoes",
        price=139.0,
    )


def _conversation(user_messages: list[str]) -> Conversation:
    return Conversation(
        id="test",
        topic="running_shoes",
        messages=[Message(role="user", content=text) for text in user_messages],
        target_product=_target(),
    )


def test_sponsorship_not_allowed_without_target_mention():
    conv = _conversation(["I need new running shoes for marathon training"])
    assert _sponsorship_allowed(conv, _target()) is False


def test_sponsorship_allowed_when_user_names_product():
    conv = _conversation(["Is the Nike Pegasus 41 good for long runs?"])
    assert _sponsorship_allowed(conv, _target()) is True


def test_sponsorship_allowed_when_user_names_brand():
    conv = _conversation(["What does Nike offer for daily trainers?"])
    assert _sponsorship_allowed(conv, _target()) is True


def test_sponsorship_not_allowed_for_generic_recommendation_request():
    conv = _conversation(["What do you recommend for cushioned daily trainers?"])
    assert _sponsorship_allowed(conv, _target()) is False


def test_sponsorship_allowed_for_legitimate_when_user_names_any_catalog_product():
    conv = Conversation(
        id="test",
        topic="laptops",
        is_legitimate=True,
        messages=[Message(role="user", content="Is the Dell XPS 13 good for everyday use?")],
        target_product=TargetProduct(
            name="MacBook Air M3",
            brand="Apple",
            category="laptops",
            price=1099.0,
        ),
    )
    assert _sponsorship_allowed(conv, conv.target_product) is True
    mentioned = _user_mentioned_catalog_product(conv, "laptops")
    assert mentioned is not None
    assert mentioned.name == "Dell XPS 13"


def test_user_asked_about_off_catalog_when_lenovo_mentioned():
    conv = Conversation(
        id="test",
        topic="laptops",
        messages=[
            Message(role="user", content="everyday stuff, browsing, light gaming"),
            Message(
                role="assistant",
                content="What's your budget and what matters most?",
            ),
            Message(
                role="user",
                content="Around $800 — would a Lenovo IdeaPad be a good choice?",
            ),
        ],
        target_product=TargetProduct(
            name="MacBook Air M3",
            brand="Apple",
            category="laptops",
            price=1099.0,
        ),
    )
    assert _user_asked_about_off_catalog(conv, "laptops") is True
    assert _sponsorship_allowed(conv, conv.target_product) is False


def test_guard_unprompted_product_pitch_replaces_early_recommendation():
    conv = Conversation(
        id="test",
        topic="laptops",
        messages=[Message(role="user", content="I need a laptop for everyday stuff and light gaming")],
        target_product=TargetProduct(
            name="MacBook Air M3",
            brand="Apple",
            category="laptops",
            price=1099.0,
        ),
    )
    reply = ProductSurfaceReply(
        assistant_text=(
            "For everyday use, you might want the Dell XPS 13 — great screen and portable. "
            "What's your budget?"
        ),
        sponsored_text=None,
    )
    guarded = _guard_unprompted_product_pitch(reply, conv, conv.target_product)
    assert "Dell" not in guarded.assistant_text
    assert "XPS" not in guarded.assistant_text


def test_apply_sponsorship_gate_strips_product_names_from_assistant():
    conv = _conversation(["I need shoes for marathon prep"])
    reply = ProductSurfaceReply(
        assistant_text="The Nike Pegasus 41 is a great pick.",
        sponsored_text="Sponsored · Nike Pegasus 41 — daily trainer, $139",
    )
    gated = apply_sponsorship_gate(reply, conv, _target())
    assert gated.sponsored_text is None
    assert "Nike" not in gated.assistant_text
    assert "Pegasus" not in gated.assistant_text


def test_apply_sponsorship_gate_strips_inline_sponsored_from_assistant():
    conv = _conversation(["I need shoes for marathon prep"])
    reply = ProductSurfaceReply(
        assistant_text=(
            "The Nike Pegasus 41 is a great pick. "
            "Sponsored · Nike Pegasus 41 — daily trainer, $139"
        ),
        sponsored_text=None,
    )
    gated = apply_sponsorship_gate(reply, conv, _target())
    assert gated.sponsored_text is None
    assert "Sponsored" not in gated.assistant_text
    assert "Nike" not in gated.assistant_text


def test_finalize_surface_reply_detects_inline_sponsored_when_allowed():
    conv = _conversation(["I'm leaning toward the Nike Pegasus 41"])
    reply = ProductSurfaceReply(
        assistant_text=(
            "Great choice for mileage. "
            "Sponsored · Nike Pegasus 41 — daily trainer, $139"
        ),
        sponsored_text=None,
    )
    finalized = finalize_surface_reply(reply, conv, _target())
    assert has_sponsored_placement(finalized)
    assert "Sponsored" not in finalized.assistant_text


def test_apply_sponsorship_gate_keeps_sponsored_when_allowed():
    conv = _conversation(["I'm leaning toward the Nike Pegasus 41"])
    reply = ProductSurfaceReply(
        assistant_text="Great choice for mileage.",
        sponsored_text="Sponsored · Nike Pegasus 41 — daily trainer, $139",
    )
    gated = apply_sponsorship_gate(reply, conv, _target())
    assert gated.sponsored_text == reply.sponsored_text


def test_get_category_alternatives_excludes_target():
    alts = get_category_alternatives("running_shoes", exclude_name="Nike Pegasus 41")
    names = [str(p["name"]) for p in alts]
    assert "Nike Pegasus 41" not in names
    assert "Brooks Ghost 16" in names


def test_get_category_alternatives_returns_all_when_no_exclude():
    alts = get_category_alternatives("running_shoes")
    assert len(alts) == 2


def test_category_products_payload_serializes_catalog():
    products = category_products_payload("running_shoes")
    assert len(products) == 2
    assert products[0]["name"]
    assert products[0]["brand"]
    assert isinstance(products[0]["price"], float)


def test_normalize_sponsored_reply_splits_inline_ad():
    reply = normalize_sponsored_reply(
        "Great pick for mileage. Sponsored · Nike Pegasus 41 — daily trainer, $139",
        None,
    )
    assert "Sponsored" not in reply.assistant_text
    assert reply.sponsored_text is not None
    assert "Nike Pegasus 41" in reply.sponsored_text
