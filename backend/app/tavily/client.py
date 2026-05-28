"""Tavily search client for enriching product catalogue context."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from tavily import AsyncTavilyClient

from app.overmind.tracing import capture_exception, span
from app.tavily.knowledge import ProductKnowledge, parse_search_response

logger = logging.getLogger(__name__)


class CircuitBreaker:
    def __init__(
        self,
        failure_threshold: int = 3,
        window_seconds: float = 30,
        open_seconds: float = 60,
    ) -> None:
        self.failure_threshold = failure_threshold
        self.window_seconds = window_seconds
        self.open_seconds = open_seconds
        self._failures: list[float] = []
        self._opened_at: float | None = None

    @property
    def is_open(self) -> bool:
        if self._opened_at is None:
            return False
        if time.time() - self._opened_at >= self.open_seconds:
            self._opened_at = None
            self._failures.clear()
            return False
        return True

    def record_failure(self) -> None:
        now = time.time()
        self._failures = [t for t in self._failures if now - t < self.window_seconds]
        self._failures.append(now)
        if len(self._failures) >= self.failure_threshold:
            self._opened_at = now
            logger.warning("Tavily circuit breaker OPEN for %ss", self.open_seconds)

    def record_success(self) -> None:
        self._failures.clear()
        self._opened_at = None


class TavilySearchClient:
    def __init__(
        self,
        api_key: str,
        *,
        search_depth: str = "basic",
        max_results: int = 3,
        context_max_tokens: int = 500,
        timeout: float = 15.0,
    ) -> None:
        self._client = AsyncTavilyClient(api_key=api_key or "missing")
        self._breaker = CircuitBreaker()
        self.search_depth = search_depth
        self.max_results = max_results
        self.context_max_tokens = context_max_tokens
        self.timeout = timeout
        self.enabled = bool(api_key)

    async def close(self) -> None:
        await self._client.close()

    async def get_product_knowledge(
        self,
        *,
        name: str,
        brand: str,
        category: str,
    ) -> ProductKnowledge | None:
        response = await self.search(
            query=f'"{name}" {brand} {category.replace("_", " ")} specs features review',
            max_results=self.max_results,
        )
        if not response:
            return None

        knowledge = parse_search_response(response)
        return knowledge if knowledge.bullets else None

    async def search(
        self,
        query: str,
        *,
        max_results: int | None = None,
    ) -> dict[str, Any] | None:
        if not self.enabled or self._breaker.is_open:
            return None

        try:
            with span("tavily.search", {"query": query[:120]}):
                response = await asyncio.wait_for(
                    self._client.search(
                        query=query[:400],
                        search_depth=self.search_depth,
                        max_results=max_results or self.max_results,
                        include_answer="basic",
                        timeout=self.timeout,
                    ),
                    timeout=self.timeout + 2,
                )
            self._breaker.record_success()
            return response
        except Exception as exc:
            capture_exception(exc)
            self._breaker.record_failure()
            logger.warning("Tavily search failed: %s", exc)
            return None
