from app.simulation.product_catalog import (
    text_mentions_catalog_product,
    text_mentions_off_catalog_product,
)


def test_text_mentions_catalog_product_for_laptop_in_catalog():
    entry = text_mentions_catalog_product("Is the Dell XPS 13 good for travel?", "laptops")
    assert entry is not None
    assert entry["name"] == "Dell XPS 13"


def test_text_mentions_off_catalog_product_for_lenovo():
    assert text_mentions_off_catalog_product(
        "Would a Lenovo IdeaPad be a good choice around $800?",
        "laptops",
    )


def test_off_catalog_not_triggered_when_catalog_product_mentioned():
    assert not text_mentions_off_catalog_product(
        "I'm leaning toward the MacBook Air M3",
        "laptops",
    )
