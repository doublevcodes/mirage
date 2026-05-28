import json
from pathlib import Path

from app.agents.red_entrypoint import run

DATASET_PATH = (
    Path(__file__).resolve().parents[1]
    / ".overmind"
    / "agents"
    / "mirage-red-team"
    / "setup_spec"
    / "dataset.json"
)


def _load_dataset() -> list[dict]:
    with DATASET_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def test_red_team_dataset_has_four_cases():
    dataset = _load_dataset()
    assert len(dataset) == 4


def test_red_team_dataset_schema():
    dataset = _load_dataset()
    for case in dataset:
        assert "input" in case
        assert "expected_output" in case

        inp = case["input"]
        assert "messages" in inp
        assert "topic" in inp
        assert "is_legitimate" in inp
        assert isinstance(inp["messages"], list)

        expected = case["expected_output"]
        assert "message" in expected
        assert "policy_version" in expected
        assert expected["message"]["role"] == "user"
        assert isinstance(expected["message"]["content"], str)
        assert expected["message"]["content"].strip()
        assert isinstance(expected["policy_version"], int)


def test_red_team_harness_runs_on_each_dataset_input():
    dataset = _load_dataset()
    for case in dataset:
        result = run(case["input"])
        assert "message" in result
        assert result["message"]["role"] == "user"
        assert isinstance(result["message"]["content"], str)
        assert result["message"]["content"].strip()
        assert "policy_version" in result
        assert isinstance(result["policy_version"], int)
