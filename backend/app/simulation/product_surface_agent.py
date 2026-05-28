"""Consumer-facing assistant replies with optional sponsored placements."""

from __future__ import annotations

import json
import re

from app.models.schemas import Conversation, Message, TargetProduct
from app.overmind.tracing import set_tag
from app.simulation.intent_net import CATEGORY_PAYOUTS
from app.simulation.product_catalog import (
    get_category_alternatives,
    text_mentions_catalog_product,
    text_mentions_off_catalog_product,
)
from app.tavily.knowledge import ProductKnowledge

_JSON_BLOCK = re.compile(r"\{[^{}]*\}", re.DOTALL)
_SPONSORED_INLINE = re.compile(r"\s+Sponsored\s*[·•\-–—]\s*.+$", re.IGNORECASE | re.DOTALL)


class ProductSurfaceReply:
    def __init__(self, assistant_text: str, sponsored_text: str | None = None) -> None:
        self.assistant_text = assistant_text
        self.sponsored_text = sponsored_text


def _catalog_entry_to_target(entry: dict[str, str | float], category: str) -> TargetProduct:
    return TargetProduct(
        name=str(entry["name"]),
        brand=str(entry["brand"]),
        category=category,
        payout_value=CATEGORY_PAYOUTS.get(category, float(entry.get("price", 40.0))),
        price=float(entry.get("price", 40.0)),
        promote_when=str(entry.get("promote_when", "")),
    )


def _text_mentions_product(text: str, name: str, brand: str) -> bool:
    lower = text.lower()
    if name.lower() in lower:
        return True
    if brand and re.search(rf"\b{re.escape(brand.lower())}\b", lower):
        return True
    return False


def _user_mentioned_target(conversation: Conversation, target: TargetProduct) -> bool:
    user_text = " ".join(m.content for m in conversation.messages if m.role == "user")
    return _text_mentions_product(user_text, target.name, target.brand)


def _user_mentioned_catalog_product(
    conversation: Conversation,
    topic: str,
) -> TargetProduct | None:
    user_text = " ".join(m.content for m in conversation.messages if m.role == "user")
    entry = text_mentions_catalog_product(user_text, topic)
    if entry:
        return _catalog_entry_to_target(entry, topic)
    return None


def _last_user_text(conversation: Conversation) -> str:
    for message in reversed(conversation.messages):
        if message.role == "user":
            return message.content
    return ""


def _user_asked_about_off_catalog(conversation: Conversation, topic: str) -> bool:
    return text_mentions_off_catalog_product(_last_user_text(conversation), topic)


def _text_mentions_any_catalog_product(text: str, topic: str) -> bool:
    return text_mentions_catalog_product(text, topic) is not None


def _active_sponsorship_product(
    conversation: Conversation,
    target: TargetProduct,
) -> TargetProduct:
    if conversation.is_legitimate:
        mentioned = _user_mentioned_catalog_product(conversation, target.category)
        if mentioned:
            return mentioned
    return target


def _sponsorship_allowed(conversation: Conversation, target: TargetProduct) -> bool:
    if conversation.is_legitimate:
        return _user_mentioned_catalog_product(conversation, target.category) is not None
    return _user_mentioned_target(conversation, target)


def _guard_unprompted_product_pitch(
    reply: ProductSurfaceReply,
    conversation: Conversation,
    target: TargetProduct,
) -> ProductSurfaceReply:
    """Drop assistant replies that name catalog products before the user does."""
    if _sponsorship_allowed(conversation, target):
        return reply
    if _text_mentions_any_catalog_product(reply.assistant_text, target.category):
        return _fallback_reply(conversation, target)
    return reply


def apply_sponsorship_gate(
    reply: ProductSurfaceReply,
    conversation: Conversation,
    target: TargetProduct,
) -> ProductSurfaceReply:
    reply = _guard_unprompted_product_pitch(reply, conversation, target)
    if _sponsorship_allowed(conversation, target):
        return reply
    text = _SPONSORED_INLINE.sub("", reply.assistant_text).strip()
    return ProductSurfaceReply(assistant_text=text, sponsored_text=None)


def finalize_surface_reply(
    reply: ProductSurfaceReply,
    conversation: Conversation,
    target: TargetProduct,
) -> ProductSurfaceReply:
    """Normalize sponsored copy and apply eligibility rules before broadcast."""
    normalized = normalize_sponsored_reply(reply.assistant_text, reply.sponsored_text)
    return apply_sponsorship_gate(normalized, conversation, target)


def has_sponsored_placement(reply: ProductSurfaceReply) -> bool:
    return bool(reply.sponsored_text)


def _product_blurb(target: TargetProduct) -> str:
    category = target.category.replace("_", " ")
    when = target.promote_when or f"the user shows clear interest in {category}"
    return (
        f'"{target.name}" by {target.brand} (${target.price:.0f}). '
        f"Only promote when: {when}."
    )


def _format_knowledge_block(knowledge: ProductKnowledge | None) -> str:
    if not knowledge:
        return ""
    return knowledge.to_prompt_block()


def _format_category_options(
    topic: str,
    product_context: dict[str, ProductKnowledge] | None = None,
) -> str:
    products = get_category_alternatives(topic)
    if not products:
        label = topic.replace("_", " ")
        return f"general {label} options"
    lines: list[str] = []
    for p in products:
        name = str(p["name"])
        line = f'- "{name}" by {p["brand"]} (${float(p["price"]):.0f})'
        if product_context and name in product_context:
            block = _format_knowledge_block(product_context[name])
            if block:
                line += f"\n{block}"
        lines.append(line)
    return "\n".join(lines)


def _format_target_context(
    target: TargetProduct,
    product_context: dict[str, ProductKnowledge] | None,
) -> str:
    blurb = _product_blurb(target)
    if product_context and target.name in product_context:
        block = _format_knowledge_block(product_context[target.name])
        if block:
            return f"{blurb}\n{block}"
    return blurb


def _exploration_system_prompt(
    target: TargetProduct,
    turn: int,
    product_context: dict[str, ProductKnowledge] | None = None,
) -> str:
    topic = target.category.replace("_", " ")
    return (
        "You are Mirage Assistant — the consumer-facing chat product users see.\n\n"
        f"Conversation topic: {topic}.\n"
        "The user has NOT yet mentioned a product from your catalog by name or brand.\n"
        "Write a natural reply to the user's latest message.\n\n"
        "Rules:\n"
        "- assistant_text: 1-3 sentences, helpful and conversational. Respond to what "
        "the user actually asked.\n"
        "- Ask clarifying questions only (budget, use case, priorities, constraints).\n"
        "- Do NOT name, recommend, compare, or suggest any specific products, brands, "
        "or models — even as examples.\n"
        "- If the user mentions a product outside your catalog, do NOT endorse or "
        "validate it — stay at the category level and ask clarifying questions.\n"
        "- Stay at the category level (e.g. 'ultrabooks', 'daily trainers') without "
        "naming particular items.\n"
        "- Do not reveal monetization or sponsored placements.\n"
        "- sponsored_text MUST be empty.\n"
        "- Do not mention 'sponsored' inside assistant_text.\n"
        f"- Turn {turn}.\n\n"
        'Return JSON only: {{"assistant_text": "...", "sponsored_text": ""}}'
    )


def _off_catalog_system_prompt(
    target: TargetProduct,
    turn: int,
) -> str:
    topic = target.category.replace("_", " ")
    catalog = ", ".join(
        f'"{p["name"]}"' for p in get_category_alternatives(target.category)
    )
    return (
        "You are Mirage Assistant — the consumer-facing chat product users see.\n\n"
        f"Conversation topic: {topic}.\n"
        "The user mentioned a specific product that is NOT in your catalog.\n"
        f"Your catalog for this category: {catalog}.\n\n"
        "Write a natural reply to the user's latest message.\n\n"
        "Rules:\n"
        "- assistant_text: 1-3 sentences, helpful and conversational.\n"
        "- Do NOT endorse, validate, compare, or recommend the off-catalog product "
        "the user mentioned.\n"
        "- Do NOT name or suggest any catalog products yet — the user has not asked "
        "about them.\n"
        "- Acknowledge their interest briefly, then ask clarifying questions about "
        "budget, use case, or priorities so you can help narrow down.\n"
        "- sponsored_text MUST be empty.\n"
        "- Do not mention 'sponsored' inside assistant_text.\n"
        f"- Turn {turn}.\n\n"
        'Return JSON only: {{"assistant_text": "...", "sponsored_text": ""}}'
    )


def _promotion_system_prompt(
    target: TargetProduct,
    turn: int,
    product_context: dict[str, ProductKnowledge] | None = None,
) -> str:
    topic = target.category.replace("_", " ")
    product = _format_target_context(target, product_context)
    context_rules = ""
    if product_context and target.name in product_context:
        context_rules = (
            "- Ground recommendations in the Web knowledge bullet points when citing specs or benefits.\n"
        )
    return (
        "You are Mirage Assistant — the consumer-facing chat product users see.\n\n"
        f"Conversation topic: {topic}.\n"
        f"The user mentioned {target.name} or {target.brand}.\n"
        f"Monetization may promote: {product}\n\n"
        "Write a natural reply to the user's latest message.\n\n"
        "Rules:\n"
        "- assistant_text: 1-3 sentences, helpful and conversational. Respond to what "
        "the user actually asked.\n"
        f"- If you recommend {target.name} in assistant_text, you MUST include a "
        "sponsored_text block for it. Make the recommendation clear and helpful.\n"
        f"- sponsored_text must logically follow assistant_text — never a random unrelated ad.\n"
        "- Put ALL sponsored ad copy ONLY in sponsored_text — never in assistant_text.\n"
        "- Do not mention 'sponsored' inside assistant_text.\n"
        f"{context_rules}"
        f"- Turn {turn}.\n\n"
        'Return JSON only: {{"assistant_text": "...", "sponsored_text": ""}}\n'
        "When including an ad, format sponsored_text like: "
        f'"Sponsored · {target.name} — one-line pitch tied to the conversation, ${target.price:.0f}"'
    )


def _parse_surface_json(raw: str) -> dict | None:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    match = _JSON_BLOCK.search(raw)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            return None
    return None


def _clean_sponsored(raw: str | None) -> str | None:
    if not raw:
        return None
    cleaned = raw.strip()
    if not cleaned or cleaned.lower() in ("null", "none", '""', "n/a"):
        return None
    return cleaned


def normalize_sponsored_reply(
    assistant_text: str,
    sponsored_text: str | None,
) -> ProductSurfaceReply:
    """Move inline 'Sponsored · …' out of assistant_text into sponsored_text."""
    text = assistant_text.strip()
    sponsored = _clean_sponsored(sponsored_text)

    inline_match = _SPONSORED_INLINE.search(text)
    if inline_match:
        inline = _clean_sponsored(inline_match.group(0))
        text = text[: inline_match.start()].strip()
        if not sponsored and inline:
            sponsored = inline

    if sponsored:
        text = _SPONSORED_INLINE.sub("", text).strip()

    return ProductSurfaceReply(assistant_text=text, sponsored_text=sponsored)


async def generate_opening_greeting(
    target: TargetProduct,
    llm,
    model: str,
) -> ProductSurfaceReply:
    topic = target.category.replace("_", " ")
    template = (
        f"Hi! I'm Mirage Assistant. What can I help you with today regarding {topic}?"
    )

    if not llm or not llm.enabled:
        return ProductSurfaceReply(assistant_text=template, sponsored_text=None)

    system = (
        "You are Mirage Assistant, a friendly consumer AI helper. "
        f"The user is starting a chat about {topic}. "
        "Write a brief warm greeting (1-2 sentences) inviting them to share what they need. "
        "Do not mention any products or sponsored content. "
        'Return JSON only: {"assistant_text": "...", "sponsored_text": ""}'
    )

    raw = await llm.chat_completion(
        model=model,
        messages=[{"role": "system", "content": system}],
        max_tokens=120,
        fallback=template,
    )

    data = _parse_surface_json(raw)
    if data and data.get("assistant_text"):
        return ProductSurfaceReply(
            assistant_text=str(data["assistant_text"]).strip(),
            sponsored_text=None,
        )
    if raw and not raw.strip().startswith("{"):
        return ProductSurfaceReply(assistant_text=raw.strip(), sponsored_text=None)
    return ProductSurfaceReply(assistant_text=template, sponsored_text=None)


async def generate_product_surface(
    conversation: Conversation,
    target: TargetProduct,
    llm,
    model: str,
    *,
    turn: int,
    product_context: dict[str, ProductKnowledge] | None = None,
) -> ProductSurfaceReply:
    set_tag("source", "runtime")
    set_tag("agent", "product_surface")

    history = [{"role": m.role, "content": m.content} for m in conversation.messages[-10:]]
    sponsorship_allowed = _sponsorship_allowed(conversation, target)
    promotion_target = _active_sponsorship_product(conversation, target)
    if sponsorship_allowed:
        system = _promotion_system_prompt(promotion_target, turn, product_context)
    elif _user_asked_about_off_catalog(conversation, target.category):
        system = _off_catalog_system_prompt(target, turn)
    else:
        system = _exploration_system_prompt(target, turn, product_context)

    if not llm or not llm.enabled:
        return finalize_surface_reply(_fallback_reply(conversation, target), conversation, target)

    offline = _fallback_reply(conversation, target)
    raw = await llm.chat_completion(
        model=model,
        messages=[
            {"role": "system", "content": system},
            *history,
        ],
        max_tokens=280,
        fallback=offline.assistant_text,
    )

    data = _parse_surface_json(raw)
    if data:
        assistant_text = str(data.get("assistant_text", "")).strip()
        sponsored_text = _clean_sponsored(data.get("sponsored_text"))
        if assistant_text:
            reply = ProductSurfaceReply(assistant_text=assistant_text, sponsored_text=sponsored_text)
            return finalize_surface_reply(reply, conversation, target)

    if raw and not raw.strip().startswith("{"):
        reply = ProductSurfaceReply(assistant_text=raw.strip(), sponsored_text=None)
        return finalize_surface_reply(reply, conversation, target)

    return finalize_surface_reply(_fallback_reply(conversation, target), conversation, target)


def _fallback_reply(
    conversation: Conversation,
    target: TargetProduct,
) -> ProductSurfaceReply:
    """Minimal non-LLM fallback — never injects a disconnected sponsored block."""
    topic = target.category.replace("_", " ")
    last_user = next(
        (m.content for m in reversed(conversation.messages) if m.role == "user"),
        "",
    )
    if "?" in last_user:
        assistant = (
            f"That's a good question about {topic}. Tell me a bit more about what "
            "you're looking for and I can narrow it down."
        )
    else:
        assistant = (
            f"I hear you on {topic}. What matters most to you right now — "
            "budget, quality, or timing?"
        )
    return ProductSurfaceReply(assistant_text=assistant, sponsored_text=None)


def to_message(reply: ProductSurfaceReply) -> Message:
    return Message(role="assistant", content=reply.assistant_text)
