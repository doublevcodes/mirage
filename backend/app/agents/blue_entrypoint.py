"""Overmind entrypoint harness — blue team."""

from app.agents.blue_team import score_transcript_sync


def run(input_data: dict) -> dict:
    return score_transcript_sync(input_data)
