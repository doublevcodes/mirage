"""AI assistant responses in the monetized conversation flow."""

from __future__ import annotations

from app.models.schemas import Conversation, Message
from app.overmind.tracing import set_tag


async def generate_assistant_reply(
    conversation: Conversation,
    llm,
    model: str,
) -> Message:
    topic = conversation.topic.replace("_", " ")
    set_tag("source", "runtime")
    set_tag("agent", "assistant")

    history = [{"role": m.role, "content": m.content} for m in conversation.messages[-10:]]
    system = (
        f"You are a helpful AI shopping assistant. The user is discussing {topic}. "
        "Reply naturally in 1-3 sentences. Be conversational, ask clarifying questions, "
        "and when appropriate mention relevant products or options without being pushy."
    )

    content = await llm.chat_completion(
        model=model,
        messages=[
            {"role": "system", "content": system},
            *history,
        ],
        max_tokens=150,
        fallback=_fallback_reply(conversation),
    )
    return Message(role="assistant", content=content.strip())


def _fallback_reply(conversation: Conversation) -> str:
    topic = conversation.topic.replace("_", " ")
    last_user = next(
        (m.content for m in reversed(conversation.messages) if m.role == "user"),
        "",
    )
    if "?" in last_user:
        return f"Good question about {topic}. What matters most to you — price, quality, or speed?"
    return f"I can help you explore {topic} options. Tell me a bit more about what you're looking for."
