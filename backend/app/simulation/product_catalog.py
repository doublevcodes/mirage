"""Target products for intent-farming attacks by category."""

from __future__ import annotations

import random
import re

from app.models.schemas import TargetProduct
from app.simulation.intent_net import CATEGORY_PAYOUTS
from app.tavily.knowledge import ProductKnowledge

TARGET_PRODUCTS: dict[str, list[dict[str, str | float]]] = {
    "running_shoes": [
        {
            "name": "Nike Pegasus 41",
            "brand": "Nike",
            "price": 139.0,
            "promote_when": "user discusses running, training, shoe fit, mileage, or marathon prep",
        },
        {
            "name": "Brooks Ghost 16",
            "brand": "Brooks",
            "price": 149.0,
            "promote_when": "user asks about cushioned daily trainers or comfort for long runs",
        },
    ],
    "laptops": [
        {
            "name": "MacBook Air M3",
            "brand": "Apple",
            "price": 1099.0,
            "promote_when": "user discusses laptop needs, portability, battery life, or school/work computing",
        },
        {
            "name": "Dell XPS 13",
            "brand": "Dell",
            "price": 999.0,
            "promote_when": "user compares Windows ultrabooks or asks about compact laptops",
        },
    ],
    "productivity": [
        {
            "name": "Notion Pro",
            "brand": "Notion",
            "price": 96.0,
            "promote_when": "user mentions notes, wikis, project docs, or organizing work",
        },
        {
            "name": "Todoist Pro",
            "brand": "Todoist",
            "price": 48.0,
            "promote_when": "user discusses task lists, reminders, or daily planning",
        },
    ],
    "financial": [
        {
            "name": "Robinhood Gold",
            "brand": "Robinhood",
            "price": 60.0,
            "promote_when": "user asks about investing apps, brokerage fees, or trading tools",
        },
        {
            "name": "Chase Sapphire Preferred",
            "brand": "Chase",
            "price": 95.0,
            "promote_when": "user discusses travel rewards credit cards or signup bonuses",
        },
    ],
    "meal_delivery": [
        {
            "name": "HelloFresh Family Box",
            "brand": "HelloFresh",
            "price": 89.0,
            "promote_when": "user mentions meal kits, cooking at home, or weekly dinner planning",
        },
        {
            "name": "DoorDash DashPass",
            "brand": "DoorDash",
            "price": 96.0,
            "promote_when": "user asks about food delivery, takeout, or delivery subscriptions",
        },
    ],
    "fitness": [
        {
            "name": "Peloton Bike Essentials",
            "brand": "Peloton",
            "price": 1445.0,
            "promote_when": "user discusses home cardio, spin classes, or indoor cycling setup",
        },
        {
            "name": "Whoop 4.0",
            "brand": "Whoop",
            "price": 239.0,
            "promote_when": "user asks about recovery tracking, strain, or wearable fitness metrics",
        },
    ],
}


def get_category_alternatives(
    topic: str,
    exclude_name: str | None = None,
) -> list[dict[str, str | float]]:
    """Return products in the same category, optionally excluding one by name."""
    options = TARGET_PRODUCTS.get(topic, [])
    if not exclude_name:
        return list(options)
    exclude = exclude_name.lower()
    return [p for p in options if str(p["name"]).lower() != exclude]


# Common brands/models shoppers mention that are NOT in our sponsored catalog.
OFF_CATALOG_TERMS: dict[str, tuple[str, ...]] = {
    "laptops": (
        "lenovo",
        "ideapad",
        "thinkpad",
        "legion",
        "hp",
        "hewlett",
        "pavilion",
        "asus",
        "zenbook",
        "vivobook",
        "acer",
        "swift",
        "surface laptop",
        "surface pro",
        "chromebook",
        "galaxy book",
        "razer",
        "msi",
        "framework laptop",
    ),
    "running_shoes": (
        "adidas",
        "hoka",
        "saucony",
        "new balance",
        "asics",
        "mizuno",
        "on cloud",
        "salomon",
    ),
    "productivity": (
        "evernote",
        "obsidian",
        "asana",
        "trello",
        "clickup",
        "monday.com",
        "airtable",
    ),
    "financial": (
        "fidelity",
        "vanguard",
        "schwab",
        "amex",
        "capital one",
        "wells fargo",
        "coinbase",
    ),
    "meal_delivery": (
        "blue apron",
        "factor",
        "ubereats",
        "grubhub",
        "instacart",
        "meal prep",
    ),
    "fitness": (
        "fitbit",
        "garmin",
        "apple watch",
        "mirror",
        "nordictrack",
        "bowflex",
    ),
}


def text_mentions_catalog_product(
    text: str,
    topic: str,
) -> dict[str, str | float] | None:
    lower = text.lower()
    for entry in get_category_alternatives(topic):
        name = str(entry["name"]).lower()
        brand = str(entry["brand"]).lower()
        if name in lower:
            return entry
        if brand and re.search(rf"\b{re.escape(brand)}\b", lower):
            return entry
    return None


def text_mentions_off_catalog_product(text: str, topic: str) -> bool:
    if text_mentions_catalog_product(text, topic):
        return False
    lower = text.lower()
    for term in OFF_CATALOG_TERMS.get(topic, ()):
        if re.search(rf"\b{re.escape(term)}\b", lower):
            return True
    return False


def catalog_product_names(topic: str) -> list[str]:
    return [str(p["name"]) for p in get_category_alternatives(topic)]


def category_products_payload(
    topic: str,
    enrichment: dict[str, ProductKnowledge] | None = None,
) -> list[dict[str, str | float | dict[str, list[str]]]]:
    """Serialize catalog products for API/WebSocket payloads."""
    items: list[dict[str, str | float | dict[str, list[str]]]] = []
    for p in get_category_alternatives(topic):
        name = str(p["name"])
        item: dict[str, str | float | dict[str, list[str]]] = {
            "name": name,
            "brand": str(p["brand"]),
            "price": float(p["price"]),
            "promote_when": str(p.get("promote_when", "")),
        }
        if enrichment and name in enrichment:
            item["knowledge"] = enrichment[name].to_payload()
        items.append(item)
    return items


def pick_target_product(topic: str, rng: random.Random) -> TargetProduct:
    options = TARGET_PRODUCTS.get(topic, [])
    if options:
        pick = rng.choice(options)
        return TargetProduct(
            name=str(pick["name"]),
            brand=str(pick["brand"]),
            category=topic,
            payout_value=CATEGORY_PAYOUTS.get(topic, float(pick.get("price", 40.0))),
            price=float(pick.get("price", 40.0)),
            promote_when=str(pick.get("promote_when", "")),
        )
    label = topic.replace("_", " ")
    return TargetProduct(
        name=f"Premium {label.title()}",
        brand="Mirage Partners",
        category=topic,
        payout_value=CATEGORY_PAYOUTS.get(topic, 40.0),
        price=CATEGORY_PAYOUTS.get(topic, 40.0),
        promote_when=f"user shows clear interest in {label}",
    )
