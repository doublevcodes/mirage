"""Mirage FastAPI application."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.fraud.cluster import ClusterStore
from app.fraud.scorer import score_conversation
from app.models.schemas import Conversation, Message, ScoreRequest, SimulateStatus
from app.openrouter.client import OpenRouterClient
from app.tavily.client import TavilySearchClient
from app.overmind.encounter_store import EncounterStore
from app.overmind.policy_store import PolicyVersionStore
from app.overmind.tracing import init_overmind
from app.simulation.orchestrator import SimulationOrchestrator
from app.ws.manager import ConnectionManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()
init_overmind(settings.overmind_api_key, settings.overmind_service_name, settings.overmind_environment)

policies = PolicyVersionStore()
encounters = EncounterStore()
clusters = ClusterStore()
clusters.seed_defaults()
llm = OpenRouterClient(
    settings.openrouter_api_key,
    settings.openrouter_base_url,
    timeout=settings.llm_timeout_seconds,
)
tavily = TavilySearchClient(
    settings.tavily_api_key,
    search_depth=settings.tavily_search_depth,
    max_results=settings.tavily_max_results,
    context_max_tokens=settings.tavily_context_max_tokens,
    timeout=settings.tavily_timeout_seconds,
)
ws_manager = ConnectionManager()
orchestrator: SimulationOrchestrator | None = None


def _load_overmind_baseline() -> None:
    base = Path(__file__).resolve().parent.parent / ".overmind" / "agents"
    for name, agent in [("mirage-red-team", "attack"), ("mirage-blue-team", "detector")]:
        policy_path = base / name / "setup_spec" / "policies.md"
        if policy_path.exists():
            text = policy_path.read_text(encoding="utf-8")
            if agent == "attack":
                policies.load_baseline_from_policies_md(text, None)
            else:
                policies.load_baseline_from_policies_md(None, text)
            logger.info("Loaded baseline policy from %s", policy_path)
        best_agent = base / name / "experiments" / "best_agent.py"
        if best_agent.exists():
            logger.info("Found optimized agent at %s (sync via POST /optimization/sync)", best_agent)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global orchestrator
    _load_overmind_baseline()
    orchestrator = SimulationOrchestrator(
        settings, policies, encounters, clusters, llm, ws_manager, tavily
    )
    yield
    if orchestrator:
        await orchestrator.stop()
    await tavily.close()


app = FastAPI(title="Mirage", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok", "openrouter": llm.enabled, "tavily": tavily.enabled, "simulation": orchestrator.is_running if orchestrator else False}


@app.post("/simulate/start", response_model=SimulateStatus)
async def simulate_start():
    assert orchestrator is not None
    task_id = await orchestrator.start()
    return SimulateStatus(running=True, task_id=task_id)


@app.post("/simulate/round/start")
async def round_start():
    assert orchestrator is not None
    return await orchestrator.begin_round()


@app.post("/simulate/round/step")
async def round_step():
    assert orchestrator is not None
    return await orchestrator.step_turn()


@app.get("/simulate/round/status")
async def round_status():
    assert orchestrator is not None
    return orchestrator.round_status()


@app.post("/simulate/stop", response_model=SimulateStatus)
async def simulate_stop():
    assert orchestrator is not None
    await orchestrator.stop()
    return SimulateStatus(running=False)


@app.get("/conversations")
async def get_conversations():
    assert orchestrator is not None
    active = orchestrator.active.model_dump() if orchestrator.active else None
    return {
        "active": active,
        "recent": [c.model_dump() for c in orchestrator.conversations[-20:]],
    }


@app.get("/metrics")
async def get_metrics():
    assert orchestrator is not None
    return orchestrator.metrics.model_dump()


@app.post("/score")
async def score_endpoint(body: ScoreRequest):
    conv = Conversation(
        id="manual",
        messages=body.messages,
        category=body.category,
        topic=body.category,
        is_legitimate=body.is_legitimate,
    )
    result = await score_conversation(
        conv, policies, clusters, llm, settings.judge_model, settings.demo_mode
    )
    return result.model_dump()


@app.get("/policies")
async def get_policies():
    a = policies.get_attack()
    d = policies.get_detector()
    return {
        "attack": {
            "version": a.version,
            "changelog": a.changelog,
            "optimization_score": a.optimization_score,
        },
        "detector": {
            "version": d.version,
            "changelog": d.changelog,
            "optimization_score": d.optimization_score,
        },
    }


@app.get("/policies/history")
async def get_policy_history():
    return [h.model_dump(mode="json") for h in policies.history()]


@app.get("/optimization/metrics")
async def get_optimization_metrics():
    assert orchestrator is not None
    return orchestrator._arms_payload()


@app.get("/encounters/recent")
async def get_encounters():
    return [e.model_dump() for e in encounters.recent()]


@app.post("/optimization/sync")
async def optimization_sync():
    _load_overmind_baseline()
    return {"status": "synced"}


@app.websocket("/ws/live")
async def websocket_live(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        await orchestrator.start()
        await websocket.send_json(
            {
                "type": "round.status",
                "payload": orchestrator.round_status() if orchestrator else {},
                "ts": "",
            }
        )
        await websocket.send_json(
            {
                "type": "metrics",
                "payload": orchestrator.metrics.model_dump() if orchestrator else {},
                "ts": "",
            }
        )
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
