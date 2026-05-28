"""Overmind tracing helpers with manual span fallback."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Any, Iterator

logger = logging.getLogger(__name__)

_overmind_ready = False
_tracer = None


def init_overmind(api_key: str | None, service_name: str, environment: str) -> bool:
    global _overmind_ready, _tracer
    if not api_key:
        logger.warning("OVERMIND_API_KEY not set — tracing disabled, using manual span no-ops")
        return False
    try:
        from overmind import init, get_tracer

        init(
            overmind_api_key=api_key,
            service_name=service_name,
            environment=environment,
            providers=["openai"],
        )
        _tracer = get_tracer()
        _overmind_ready = True
        logger.info("Overmind tracing initialized for %s", service_name)
        return True
    except Exception as exc:
        logger.warning("Overmind init failed: %s — continuing without OTLP export", exc)
        return False


def set_tag(key: str, value: str) -> None:
    if not _overmind_ready:
        return
    try:
        from overmind import set_tag as om_set_tag

        om_set_tag(key, value)
    except Exception:
        pass


def capture_exception(exc: Exception) -> None:
    if not _overmind_ready:
        return
    try:
        from overmind import capture_exception as om_capture

        om_capture(exc)
    except Exception:
        pass


def make_prompt_string(prompt_id: str, template: str, kwargs: dict[str, Any]) -> str | Any:
    """Return PromptString when Overmind available, else formatted template."""
    try:
        from opentelemetry.overmind.prompt import PromptString

        return PromptString(id=prompt_id, template=template, kwargs=kwargs)
    except Exception:
        text = template
        for k, v in kwargs.items():
            text = text.replace("{" + k + "}", str(v))
        return text


@contextmanager
def span(name: str, attributes: dict[str, Any] | None = None) -> Iterator[None]:
    attrs = attributes or {}
    if _overmind_ready and _tracer is not None:
        with _tracer.start_as_current_span(name) as s:
            for k, v in attrs.items():
                s.set_attribute(k, v)
            yield
    else:
        yield
