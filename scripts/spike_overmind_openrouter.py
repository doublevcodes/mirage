#!/usr/bin/env python3
"""Day-1 spike: verify Overmind auto-traces openai SDK calls via OpenRouter."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from overmind import init

init(
    overmind_api_key=os.getenv("OVERMIND_API_KEY"),
    service_name="mirage-spike",
    environment="development",
    providers=["openai"],
)

from openai import OpenAI

api_key = os.getenv("OPENROUTER_API_KEY")
if not api_key:
    print("Set OPENROUTER_API_KEY to run live spike. Skipping LLM call.")
    print("Overmind init succeeded — manual span fallback available if traces missing.")
    sys.exit(0)

client = OpenAI(
    base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
    api_key=api_key,
)
response = client.chat.completions.create(
    model=os.getenv("GENERATION_MODEL", "openai/gpt-4.1-mini"),
    messages=[{"role": "user", "content": "Say 'overmind-trace-test' only."}],
    max_tokens=20,
)
print(response.choices[0].message.content)
print("Check console.overmindlab.ai for trace within 60s.")
