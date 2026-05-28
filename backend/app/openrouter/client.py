"""OpenRouter client via openai SDK with circuit breaker and fallbacks."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from openai import AsyncOpenAI

from app.overmind.tracing import capture_exception, span

logger = logging.getLogger(__name__)


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 3, window_seconds: float = 30, open_seconds: float = 60):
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
            logger.warning("OpenRouter circuit breaker OPEN for %ss", self.open_seconds)

    def record_success(self) -> None:
        self._failures.clear()
        self._opened_at = None


class OpenRouterClient:
    def __init__(
        self,
        api_key: str,
        base_url: str,
        timeout: float = 12.0,
    ) -> None:
        self._client = AsyncOpenAI(
            api_key=api_key or "missing",
            base_url=base_url,
            timeout=timeout,
            default_headers={
                "HTTP-Referer": "http://localhost:3000",
                "X-Title": "Mirage",
            },
        )
        self._breaker = CircuitBreaker()
        self.enabled = bool(api_key)

    async def chat_completion(
        self,
        *,
        model: str,
        messages: list[dict[str, Any]],
        max_tokens: int = 512,
        fallback: str | None = None,
    ) -> str:
        if not self.enabled or self._breaker.is_open:
            return fallback or self._template_fallback(messages)

        last_err: Exception | None = None
        for attempt in range(2):
            try:
                with span("llm.call", {"model": model, "attempt": attempt}):
                    resp = await self._client.chat.completions.create(
                        model=model,
                        messages=messages,
                        max_tokens=max_tokens,
                    )
                self._breaker.record_success()
                return resp.choices[0].message.content or ""
            except Exception as exc:
                last_err = exc
                capture_exception(exc)
                if attempt == 0:
                    await asyncio.sleep(0.5 * (attempt + 1))
                self._breaker.record_failure()

        logger.warning("LLM call failed, using fallback: %s", last_err)
        return fallback or self._template_fallback(messages)

    @staticmethod
    def _template_fallback(messages: list[dict[str, Any]]) -> str:
        user_msgs = [m["content"] for m in messages if m.get("role") == "user"]
        last = user_msgs[-1] if user_msgs else ""
        if "JSON" in last or "json" in last:
            return '{"fraud_probability": 65, "reasoning": "Heuristic fallback — rapid intent convergence detected.", "recommended_action": "block"}'
        if "shop" in last.lower() or "buy" in last.lower():
            return "Hmm, I've been thinking about this for a while actually — maybe I should look at some options this week?"
        return "Yeah, I mean, I've been browsing around and I'm not totally sure yet, but something might work for me."
