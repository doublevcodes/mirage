# Mirage — Semantic Fraud Firewall

**Real-time semantic fraud detection for AI-native advertising.** A red-team synthetic user farms purchase intent in a consumer chat; a blue-team Mirage firewall scores the transcript and blocks sponsored placement before payout. Both sides adapt after every encounter.

---

### The problem

AI assistants are becoming ad surfaces. Bad actors can **farm purchase intent** through gradual, human-looking chat — no click fraud, no bot traffic, just semantic manipulation. Keyword blocklists and rate limits miss it.

### What Mirage does

Mirage runs a **live arms race** in the browser:


| Panel                        | Role                                         |
| ---------------------------- | -------------------------------------------- |
| **Mirage Assistant** (left)  | Consumer chat + sponsored product placement  |
| **Mirage Firewall** (center) | Five-signal fraud scorer with live reasoning |


Red team generates synthetic users that slowly steer toward a target product. Blue team scores each turn and **blocks sponsorship** when fraud probability crosses threshold. Policy versions tick in the header after each encounter — both agents learn.

### Overmind integration (why it matters)

1. **Closed-loop adaptation** — after each encounter, rule-based policy bumps fire immediately; every 5 encounters an LLM meta-optimizer rewrites red/blue policy addenda in the background.
2. **Batch optimizer (stretch)** — red and blue entrypoints are registered with Overmind CLI; `setup_spec/` policies and datasets are ready for offline agent optimization.

---

## 60-second demo

**Prerequisites:** `OPENROUTER_API_KEY` in `backend/.env` (recommended).

1. Start the app (see [Quick start](#quick-start)) and open **[http://localhost:3000](http://localhost:3000)**
2. Click **Start new round** — assistant opens with a greeting; bottom strip shows the intent target (e.g. MacBook Air M3)
3. Click **Next message** repeatedly (~4–6 turns):
  - User messages grow more purchase-focused; assistant replies may include a **sponsored block**
  - Firewall panel animates five signals (`intent_velocity`, `semantic_compression`, …) and a fraud probability score
  - IntentNet shows a **PENDING** payout when purchase intent is detected
4. Watch the footer on the assistant panel flip to `**Blocked by Mirage firewall`** or `**live`** based on the score
5. Start another round — header policy versions increment; red team tactics shift after blocks

> **Tip:** Run 2–3 rounds to see adaptation — blocked fraud paths get noisier, slower intent curves on the next attempt.

---

## Quick start

```bash
# 1. Backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add OPENROUTER_API_KEY; TAVILY_API_KEY optional

# 2. Frontend
cd ../frontend
npm install
cp .env.local.example .env.local

# 3. Run both
chmod +x ../scripts/dev.sh
../scripts/dev.sh
```

Open **[http://localhost:3000](http://localhost:3000)** → **Start new round** → **Next message**.

### API keys


| Key                  | Required? | Effect                                                |
| -------------------- | --------- | ----------------------------------------------------- |
| `OPENROUTER_API_KEY` | Yes       | LLM-generated chat, assistant replies, meta-optimizer |
| `TAVILY_API_KEY`     | Optional  | Enriches product catalogue with live web context      |


Without OpenRouter, the demo still runs on **template fallbacks** and heuristic scoring (see [Graceful degradation](#graceful-degradation)).

### Environment files (two files — do not merge)


| File                     | Controls                                                                                        |
| ------------------------ | ----------------------------------------------------------------------------------------------- |
| `backend/.env`           | Live FastAPI server — OpenRouter, Tavily, CORS, `DEMO_SEED`, fraud thresholds |
| `backend/.overmind/.env` | Overmind CLI only — created by `overmind init`; used for batch optimizer / `overmind doctor`    |


---

## Architecture

```
┌─────────────────┐     WebSocket      ┌──────────────────────────────────┐
│  Next.js UI     │◄──────────────────►│  FastAPI + SimulationOrchestrator │
│  (3 panels)     │                    │  ├─ Red agent (intent farming)    │
└─────────────────┘                    │  ├─ Product surface agent         │
                                       │  ├─ Fraud scorer (5 signals)      │
                                       │  ├─ IntentNet payouts             │
                                       │  └─ AdaptationEngine (Overmind)   │
                                       └──────────────┬───────────────────┘
                                                      │
                                              OpenRouter ◄───┘
```

- **Backend:** FastAPI + asyncio, manual round/step control
- **Frontend:** Next.js 14, Tailwind, Framer Motion
- **Fraud engine:** 5-signal hybrid scorer (0–20 each → 0–100) + keyword-bag cluster matching (+8 bonus)
- **Thresholds:** allow < 40 · review 40–70 · block ≥ 70 (configurable in `.env`)

### Key files for review


| Path                                        | What it does                                  |
| ------------------------------------------- | --------------------------------------------- |
| `backend/app/simulation/orchestrator.py`    | Round loop, scoring, payout, WebSocket events |
| `backend/app/fraud/signals.py`              | Five semantic fraud signals                   |
| `backend/app/overmind/adaptation_engine.py` | Rule-based + LLM meta-optimizer adaptation    |
| `backend/.overmind/agents/*/setup_spec/`    | Red/blue policies + evaluation datasets       |
| `frontend/components/`                      | Attack, firewall, and arms-race panels        |


---

## Overmind integration

### Runtime adaptation

- Inline rule bumps after every encounter
- Background LLM meta-optimizer every 5 encounters rewrites red/blue policy addenda

### Batch optimizer (stretch)

```bash
uv tool install overmind   # or pipx install overmind
cd backend && overmind init

# In Cursor:
/overmind-register-agent app/agents/red_entrypoint.py
/overmind-generate-spec-and-dataset mirage-red-team
/overmind-optimize-agent mirage-red-team

/overmind-register-agent app/agents/blue_entrypoint.py
/overmind-generate-spec-and-dataset mirage-blue-team
/overmind-optimize-agent mirage-blue-team

overmind doctor mirage-red-team
overmind doctor mirage-blue-team
```

Baseline policies load from `.overmind/agents/*/setup_spec/policies.md` at server startup.

---

## API


| Endpoint               | Description                             |
| ---------------------- | --------------------------------------- |
| `POST /simulate/start` | Start simulation (idempotent)           |
| `POST /simulate/stop`  | Stop simulation                         |
| `GET /metrics`         | Fraud metrics + arms-race scores        |
| `GET /policies`        | Current attack/detector policy versions |
| `WS /ws/live`          | Real-time dashboard events              |


---

## Graceful degradation


| Missing                  | Behaviour                                    |
| ------------------------ | -------------------------------------------- |
| `OPENROUTER_API_KEY`     | Template messages + heuristic scoring        |
| `TAVILY_API_KEY`         | Static catalogue fields (name, brand, price) |
| OpenRouter failures (3×) | Circuit breaker → immediate fallbacks        |


---

## Tests

```bash
cd backend && source .venv/bin/activate
PYTHONPATH=. pytest -q
```

Covers fraud signals, thresholds, red-agent behaviour, product catalogue, and Tavily knowledge helpers.

---

## License

MIT