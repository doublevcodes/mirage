"""Overmind entrypoint harness — red team."""

from app.agents.red_team import generate_conversation_turn_sync


def run(input_data: dict) -> dict:
    return generate_conversation_turn_sync(input_data)
