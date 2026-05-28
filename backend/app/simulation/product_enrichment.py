"""Fetch live product context from Tavily for catalogue items."""

from __future__ import annotations

import asyncio
import logging

from app.simulation.product_catalog import get_category_alternatives
from app.tavily.client import TavilySearchClient
from app.tavily.knowledge import ProductKnowledge

logger = logging.getLogger(__name__)


async def enrich_category_products(
    topic: str,
    tavily: TavilySearchClient | None,
) -> dict[str, ProductKnowledge]:
    """Return product name -> structured web knowledge for a category."""
    if not tavily or not tavily.enabled:
        return {}

    products = get_category_alternatives(topic)
    if not products:
        return {}

    tasks = [
        tavily.get_product_knowledge(
            name=str(product["name"]),
            brand=str(product["brand"]),
            category=topic,
        )
        for product in products
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    enrichment: dict[str, ProductKnowledge] = {}
    for product, result in zip(products, results, strict=True):
        name = str(product["name"])
        if isinstance(result, Exception):
            logger.warning("Product enrichment failed for %s: %s", name, result)
            continue
        if isinstance(result, ProductKnowledge) and result.bullets:
            enrichment[name] = result
    return enrichment
