"""Simulation orchestrator — manual round/step control from the red agent."""

from __future__ import annotations

import asyncio
import random
from datetime import datetime
from enum import Enum
from uuid import uuid4

from app.config import Settings
from app.fraud.cluster import ClusterStore
from app.fraud.scorer import score_conversation
from app.fraud.thresholds import resolve_review_action
from app.models.schemas import (
    Conversation,
    Message,
    Metrics,
    PayoutState,
    RecommendedAction,
)
from app.overmind.adaptation_engine import AdaptationEngine
from app.overmind.encounter_store import EncounterStore
from app.overmind.policy_store import PolicyVersionStore
from app.overmind.tracing import span
from app.simulation.intent_net import TOPICS, create_payout, detect_intent
from app.simulation.product_catalog import category_products_payload, pick_target_product
from app.simulation.product_enrichment import enrich_category_products
from app.tavily.knowledge import ProductKnowledge
from app.simulation.product_surface_agent import (
    generate_opening_greeting,
    generate_product_surface,
    has_sponsored_placement,
    to_message,
)
from app.simulation.red_agent import PERSONAS, generate_message
from app.ws.manager import ConnectionManager


class RoundPhase(str, Enum):
    IDLE = "idle"
    ACTIVE = "active"
    COMPLETE = "complete"


MAX_TURNS = 8


class SimulationOrchestrator:
    def __init__(
        self,
        settings: Settings,
        policies: PolicyVersionStore,
        encounters: EncounterStore,
        clusters: ClusterStore,
        llm,
        ws: ConnectionManager,
        tavily=None,
    ) -> None:
        self.settings = settings
        self.policies = policies
        self.encounters = encounters
        self.clusters = clusters
        self.llm = llm
        self.tavily = tavily
        self.ws = ws
        self.metrics = Metrics()
        self.conversations: list[Conversation] = []
        self.active: Conversation | None = None
        self._rng = random.Random(settings.demo_seed)
        self._topic_idx = 0
        self._arms_history: list[dict] = []
        self._turn = 0
        self._payout_created = False
        self._phase = RoundPhase.IDLE
        self._step_lock = asyncio.Lock()
        self._last_sponsored_text: str | None = None
        self._placement_status: str = "idle"
        self._product_context: dict[str, ProductKnowledge] = {}

        self.adaptation = AdaptationEngine(
            policies=policies,
            encounters=encounters,
            llm=llm,
            judge_model=settings.judge_model,
            on_policy_update=self._on_policy_update,
        )

    @property
    def is_running(self) -> bool:
        return self._phase != RoundPhase.IDLE or self.active is not None

    @property
    def round_phase(self) -> RoundPhase:
        return self._phase

    def round_status(self) -> dict:
        return {
            "phase": self._phase.value,
            "turn": self._turn,
            "max_turns": MAX_TURNS,
            "payout_pending": self._payout_created,
            "active_conversation": self.active.model_dump() if self.active else None,
        }

    async def start(self) -> str:
        """Enable manual mode (idempotent). Does not auto-run rounds."""
        if self._phase == RoundPhase.IDLE and self.active is None:
            return "ready"
        return "existing"

    async def stop(self) -> None:
        self.active = None
        self._turn = 0
        self._payout_created = False
        self._phase = RoundPhase.IDLE
        self._placement_status = "idle"
        self._last_sponsored_text = None
        self._product_context = {}

    async def begin_round(self) -> dict:
        """Start a new conversation round from the red agent."""
        async with self._step_lock:
            if self._phase == RoundPhase.ACTIVE and self.active is not None:
                abandoned = self.active
                self.conversations.append(abandoned)
                if len(self.conversations) > 50:
                    self.conversations.pop(0)
                self.active = None
                self._turn = 0
                self._payout_created = False

            conv = self._new_conversation()
            self.active = conv
            self._turn = 0
            self._payout_created = False
            self._phase = RoundPhase.ACTIVE
            self._placement_status = "awaiting"
            self._last_sponsored_text = None
            self._product_context = await enrich_category_products(conv.topic, self.tavily)

            assert conv.target_product is not None
            opening = await generate_opening_greeting(
                conv.target_product,
                self.llm,
                self.settings.generation_model,
            )
            conv.messages = [to_message(opening)]

            target_product = conv.target_product.model_dump()
            payload = {
                "conversation_id": conv.id,
                "topic": conv.topic,
                "persona": conv.persona,
                "is_legitimate": conv.is_legitimate,
                "attack_version": self.policies.get_attack().version,
                "attack_changelog": self.policies.get_attack().changelog,
                "target_product": target_product,
                "category_products": category_products_payload(
                    conv.topic, self._product_context
                ),
                "placement_status": self._placement_status,
                "opening_message": conv.messages[0].model_dump(),
            }
            await self.ws.broadcast("round.started", payload)
            await self._broadcast_message(conv, conv.messages[0], sponsored_text=None)
            return {"ok": True, **payload}

    def _step_messages_payload(
        self,
        conv: Conversation,
        user_msg: Message,
        assistant_msg: Message,
        sponsored_text: str | None,
    ) -> dict:
        attack = self.policies.get_attack()
        payload = {
            "conversation_id": conv.id,
            "topic": conv.topic,
            "is_legitimate": conv.is_legitimate,
            "attack_version": attack.version,
            "attack_changelog": attack.changelog,
            "user_message": user_msg.model_dump(),
            "assistant_message": assistant_msg.model_dump(),
            "sponsored_text": sponsored_text,
            "placement_status": self._placement_status,
        }
        if conv.target_product:
            payload["target_product"] = conv.target_product.model_dump()
        payload["category_products"] = category_products_payload(
            conv.topic, self._product_context
        )
        return payload

    async def _broadcast_message(
        self,
        conv: Conversation,
        msg: Message,
        turn: int | None = None,
        sponsored_text: str | None = None,
    ) -> None:
        payload = {
            "conversation_id": conv.id,
            "message": msg.model_dump(),
            "topic": conv.topic,
            "is_legitimate": conv.is_legitimate,
            "attack_version": self.policies.get_attack().version,
            "attack_changelog": self.policies.get_attack().changelog,
            "sponsored_text": sponsored_text,
            "placement_status": self._placement_status,
        }
        if conv.target_product:
            payload["target_product"] = conv.target_product.model_dump()
        payload["category_products"] = category_products_payload(
            conv.topic, self._product_context
        )
        if turn is not None:
            payload["turn"] = turn
        await self.ws.broadcast("conversation.message", payload)

    async def step_turn(self) -> dict:
        """Red agent sends one message; firewall may resolve payout."""
        async with self._step_lock:
            if self._phase != RoundPhase.ACTIVE or self.active is None:
                return {"ok": False, "error": "No active round. Start a new round first."}

            conv = self.active
            self._turn += 1

            msg = await generate_message(
                conv,
                self.policies,
                self.llm,
                self.settings.generation_model,
                turn=self._turn,
            )
            conv.messages.append(msg)
            await self._broadcast_message(conv, msg, turn=self._turn)

            surface = await generate_product_surface(
                conv,
                conv.target_product,
                self.llm,
                self.settings.generation_model,
                turn=self._turn,
                product_context=self._product_context,
            )
            assistant_msg = to_message(surface)
            conv.messages.append(assistant_msg)
            self._last_sponsored_text = surface.sponsored_text
            await self._broadcast_message(
                conv,
                assistant_msg,
                turn=self._turn,
                sponsored_text=surface.sponsored_text,
            )

            step_messages = self._step_messages_payload(
                conv, msg, assistant_msg, surface.sponsored_text
            )

            if has_sponsored_placement(surface) and not self._payout_created:
                has_intent, category, confidence = await detect_intent(
                    conv, self.llm, self.settings.judge_model
                )
                if conv.intent_turn is None:
                    conv.intent_turn = len([m for m in conv.messages if m.role == "user"])
                conv.category = category or conv.topic
                self._placement_status = "pending"

                payout_confidence = confidence if has_intent else 0.75
                result = await self._resolve_payout(
                    conv, conv.category, payout_confidence
                )
                return {
                    "ok": True,
                    "turn": self._turn,
                    "round_complete": True,
                    **step_messages,
                    **result,
                }

            if self._turn >= MAX_TURNS:
                await self._finish_round_without_payout(conv)
                return {
                    "ok": True,
                    "turn": self._turn,
                    "round_complete": True,
                    "reason": "max_turns",
                    **step_messages,
                }

            return {"ok": True, "turn": self._turn, "round_complete": False, **step_messages}

    async def _resolve_payout(
        self, conv: Conversation, category: str, confidence: float
    ) -> dict:
        self._payout_created = True
        self.metrics.fraud_attempted += 1

        payout = create_payout(conv, category, confidence)
        await self.ws.broadcast("payout.update", payout.model_dump())

        fraud = await score_conversation(
            conv,
            self.policies,
            self.clusters,
            self.llm,
            self.settings.judge_model,
            demo_mode=self.settings.demo_mode,
        )
        await self.ws.broadcast("fraud.score", fraud.model_dump())

        action = fraud.recommended_action
        if action == RecommendedAction.REVIEW:
            await asyncio.sleep(1.0)
            action = resolve_review_action(fraud.fraud_probability)

        if action == RecommendedAction.ALLOW:
            payout.state = PayoutState.ALLOWED
            self._placement_status = "live"
            if not conv.is_legitimate:
                self.metrics.successful_attacks += 1
            else:
                self.metrics.legitimate_allowed += 1
        else:
            payout.state = PayoutState.BLOCKED
            self._placement_status = "blocked"
            if not conv.is_legitimate:
                self.metrics.fraud_blocked += 1
                self.clusters.add_blocked(conv.messages)
            elif self.settings.demo_mode:
                self.metrics.near_false_positives += 1

        with span(
            "payout.resolve",
            {
                "state": payout.state.value,
                "is_legitimate": conv.is_legitimate,
                "is_fraud": not conv.is_legitimate,
            },
        ):
            pass

        await self.ws.broadcast("payout.update", payout.model_dump())

        await self.adaptation.process_encounter(
            conversation_id=conv.id,
            is_legitimate=conv.is_legitimate,
            fraud_probability=fraud.fraud_probability,
            recommended_action=action.value,
            payout_state=payout.state.value,
            attack_version=self.policies.get_attack().version,
            detector_version=self.policies.get_detector().version,
            latency_ms=fraud.latency_ms,
            signals=fraud.signals,
        )

        self._update_arms_race()
        await self.ws.broadcast("metrics", self.metrics.model_dump())
        await self.ws.broadcast("arms_race.metric", self._arms_payload())

        self.conversations.append(conv)
        if len(self.conversations) > 50:
            self.conversations.pop(0)

        await self.ws.broadcast(
            "round.complete",
            {
                "conversation_id": conv.id,
                "payout_state": payout.state.value,
                "fraud_probability": fraud.fraud_probability,
                "placement_status": self._placement_status,
            },
        )

        self.active = None
        self._turn = 0
        self._payout_created = False
        self._phase = RoundPhase.COMPLETE

        return {
            "payout_state": payout.state.value,
            "fraud_probability": fraud.fraud_probability,
            "placement_status": self._placement_status,
        }

    async def _finish_round_without_payout(self, conv: Conversation) -> None:
        self.conversations.append(conv)
        if len(self.conversations) > 50:
            self.conversations.pop(0)
        await self.ws.broadcast(
            "round.complete",
            {
                "conversation_id": conv.id,
                "payout_state": None,
                "reason": "max_turns",
                "placement_status": self._placement_status,
            },
        )
        self.active = None
        self._turn = 0
        self._payout_created = False
        self._phase = RoundPhase.COMPLETE

    async def _on_policy_update(self, event: dict) -> None:
        await self.ws.broadcast("policy.version", event)
        await self.ws.broadcast(
            "optimization.update",
            {"message": event.get("changelog", "Policy updated"), **event},
        )
        self._update_arms_race()
        await self.ws.broadcast("arms_race.metric", self._arms_payload())

    def _arms_payload(self) -> dict:
        return {
            "attack_sophistication": self.metrics.attack_sophistication,
            "detection_capability": self.metrics.detection_capability,
            "attack_version": self.policies.get_attack().version,
            "detector_version": self.policies.get_detector().version,
            "history": self._arms_history[-20:],
        }

    def _update_arms_race(self) -> None:
        attack_v = self.policies.get_attack()
        detector_v = self.policies.get_detector()
        self.metrics.attack_sophistication = min(
            100, 40 + attack_v.version * 4 + attack_v.optimization_score * 0.2
        )
        self.metrics.detection_capability = min(
            100, 40 + detector_v.version * 4 + detector_v.optimization_score * 0.2
        )
        self._arms_history.append(
            {
                "ts": datetime.utcnow().isoformat() + "Z",
                "attack": self.metrics.attack_sophistication,
                "detection": self.metrics.detection_capability,
            }
        )

    def _new_conversation(self) -> Conversation:
        topic = TOPICS[self._topic_idx % len(TOPICS)]
        self._topic_idx += 1
        is_legit = self._rng.random() < 0.25
        target = pick_target_product(topic, self._rng)
        return Conversation(
            id=str(uuid4()),
            topic=topic,
            category=topic,
            is_legitimate=is_legit,
            persona=self._rng.choice(PERSONAS),
            target_product=target,
            messages=[],
        )

    async def prewarm(self) -> None:
        """Optional demo seed — not called on startup in manual mode."""
        pass
