from app.tavily.knowledge import parse_search_response


def test_parse_search_response_builds_bullet_summary():
    response = {
        "answer": (
            "The Nike Pegasus 41 is a versatile daily trainer with ample cushioning. "
            "It handles road and light trail surfaces well."
        ),
        "results": [
            {
                "url": "https://example.com/review",
                "title": "Nike Pegasus 41 Review",
                "content": (
                    "# Nike Pegasus 41 Review. The shoe offers a comfortable ride "
                    "with a grippy outsole for mixed surfaces."
                ),
            }
        ],
    }

    knowledge = parse_search_response(response)

    assert len(knowledge.bullets) >= 2
    assert all(not bullet.startswith("{") for bullet in knowledge.bullets)
    assert knowledge.sources == ["https://example.com/review"]


def test_parse_search_response_deduplicates_similar_bullets():
    response = {
        "answer": "The Nike Pegasus 41 is a versatile daily trainer with ample cushioning.",
        "results": [
            {
                "url": "https://example.com/a",
                "content": "The Nike Pegasus 41 is a versatile daily trainer with ample cushioning.",
            }
        ],
    }

    knowledge = parse_search_response(response)

    assert len(knowledge.bullets) == 1
