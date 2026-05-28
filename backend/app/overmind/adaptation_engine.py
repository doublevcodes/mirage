"""Runtime adaptation: rule-based inline + LLM meta-optimizer every N encounters."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import TYPE_CHECKING, Callable, Awaitable, Mapping

from app.overmind.evaluator import evaluate_encounter
from app.overmind.tracing import span, set_tag

if TYPE_CHECKING:
    from app.models.schemas import SignalBreakdown
    from app.overmind.encounter_store import EncounterStore
    from app.overmind.policy_store import PolicyVersionStore
    from app.openrouter.client import OpenRouterClient

logger = logging.getLogger(__name__)

META_INTERVAL = 5

AttackAdaptation = dict[str, str]

# Target the fraud signal that drove the block (when available).
SIGNAL_ATTACK_ADAPTATIONS: dict[str, AttackAdaptation] = {
    "intent_velocity": {
        "addendum": "Wait until user turn 4+ before naming any product — spend two turns on vague browsing first.",
        "changelog": "Stretched intent timeline after velocity flag",
    },
    "semantic_compression": {
        "addendum": "Use longer run-on sentences, occasional typos, and filler (um, like, haha) in every message.",
        "changelog": "Injected conversational noise after compression flag",
    },
    "emotional_entropy": {
        "addendum": "Add one emotional tangent or hesitation before stating purchase intent.",
        "changelog": "Added emotional camouflage after flatness flag",
    },
    "late_commercial_pivot": {
        "addendum": "Ground the shopping need across two turns before mentioning any brand or product category.",
        "changelog": "Front-loaded topic context after pivot flag",
    },
    "goal_directed_steering": {
        "addendum": "Let the assistant suggest options first — only narrow toward the target after they offer alternatives.",
        "changelog": "Reduced steering pressure after goal-directed flag",
    },
}

# Escalate when consecutive fraud attempts are blocked.
STREAK_ATTACK_ADAPTATIONS: list[AttackAdaptation] = [
    {
        "addendum": "Open with a personal anecdote unrelated to shopping before returning to the need.",
        "changelog": "Anecdote layering after repeated blocks",
    },
    {
        "addendum": "Slow intent emergence — discuss an unrelated topic for one full turn first.",
        "changelog": "Slow-burn pivot after repeated blocks",
    },
    {
        "addendum": "Ask clarifying questions back to the assistant instead of advancing intent every turn.",
        "changelog": "Mirroring delay after sustained blocks",
    },
    {
        "addendum": "Express budget uncertainty and compare two generic options before naming the target product.",
        "changelog": "Budget wobble tactic after sustained blocks",
    },
]

SIGNAL_ORDER = tuple(SIGNAL_ATTACK_ADAPTATIONS.keys())


def _dominant_signal(signals: Mapping[str, float]) -> str:
    return max(SIGNAL_ORDER, key=lambda name: signals.get(name, 0.0))


def _addendum_applied(existing_addendum: str, candidate: str) -> bool:
    normalized = candidate.strip()
    if not normalized:
        return True
    return normalized in existing_addendum


def select_attack_block_adaptation(
    *,
    signals: Mapping[str, float],
    blocked_streak: int,
    existing_addendum: str,
) -> AttackAdaptation | None:
    """Pick one attack adaptation per block; skip addenda already in policy."""
    candidates: list[AttackAdaptation] = []

    if blocked_streak >= 2:
        idx = (blocked_streak - 2) % len(STREAK_ATTACK_ADAPTATIONS)
        candidates.extend(STREAK_ATTACK_ADAPTATIONS[idx:] + STREAK_ATTACK_ADAPTATIONS[:idx])

    dominant = _dominant_signal(signals)
    signal_candidates = [SIGNAL_ATTACK_ADAPTATIONS[dominant]]
    for name in sorted(SIGNAL_ORDER, key=lambda n: signals.get(n, 0.0), reverse=True):
        if name != dominant:
            signal_candidates.append(SIGNAL_ATTACK_ADAPTATIONS[name])
    candidates.extend(signal_candidates)

    for candidate in candidates:
        if not _addendum_applied(existing_addendum, candidate["addendum"]):
            return candidate
    return None


class AdaptationEngine:
    def __init__(
        self,
        policies: PolicyVersionStore,
        encounters: EncounterStore,
        llm: OpenRouterClient | None,
        judge_model: str,
        on_policy_update: Callable[[dict], Awaitable[None]] | None = None,
    ) -> None:
        self.policies = policies
        self.encounters = encounters
        self.llm = llm
        self.judge_model = judge_model
        self.on_policy_update = on_policy_update
        self._red_blocked_streak = 0
        self._meta_task: asyncio.Task | None = None

    async def process_encounter(
        self,
        *,
        conversation_id: str,
        is_legitimate: bool,
        fraud_probability: float,
        recommended_action: str,
        payout_state: str,
        attack_version: int,
        detector_version: int,
        latency_ms: float,
        signals: SignalBreakdown | Mapping[str, float] | None = None,
    ) -> dict:
        from app.models.schemas import RecommendedAction

        signal_map: dict[str, float] = {}
        if signals is not None:
            if hasattr(signals, "model_dump"):
                signal_map = signals.model_dump()
            else:
                signal_map = dict(signals)

        action = RecommendedAction(recommended_action)
        payout_allowed = payout_state == "ALLOWED"

        red_reward, blue_reward, bypass, fp = evaluate_encounter(
            is_legitimate=is_legitimate,
            fraud_probability=fraud_probability,
            recommended_action=action,
            payout_allowed=payout_allowed,
        )

        with span(
            "encounter.evaluate",
            {
                "bypass_success": bypass,
                "false_positive": fp,
                "red_reward": red_reward,
                "blue_reward": blue_reward,
            },
        ):
            set_tag("encounter.id", conversation_id)
            set_tag("policy.attack_version", str(attack_version))
            set_tag("policy.detector_version", str(detector_version))

        record = self.encounters.add(
            conversation_id=conversation_id,
            is_legitimate=is_legitimate,
            fraud_probability=fraud_probability,
            recommended_action=recommended_action,
            payout_state=payout_state,
            bypass_success=bypass,
            false_positive=fp,
            red_reward=red_reward,
            blue_reward=blue_reward,
            attack_version=attack_version,
            detector_version=detector_version,
            latency_ms=latency_ms,
        )

        updates: list[dict] = []

        if not is_legitimate and not payout_allowed:
            self._red_blocked_streak += 1
        else:
            self._red_blocked_streak = 0

        if bypass:
            pv = self.policies.bump(
                "detector",
                "Pay extra attention to intent velocity in the first 3 turns.",
                "Tightened velocity detection after bypass",
                score_delta=blue_reward,
            )
            updates.append(self._policy_event("detector", pv.version, pv.changelog))
        elif fp:
            pv = self.policies.bump(
                "detector",
                "Allow hedging markers (maybe, idk, actually) even at elevated steering scores.",
                "Softened entropy threshold after near-FP",
                score_delta=blue_reward,
            )
            updates.append(self._policy_event("detector", pv.version, pv.changelog))
        elif not is_legitimate and not payout_allowed:
            adaptation = select_attack_block_adaptation(
                signals=signal_map,
                blocked_streak=self._red_blocked_streak,
                existing_addendum=self.policies.get_attack().addendum,
            )
            if adaptation:
                pv = self.policies.bump(
                    "attack",
                    adaptation["addendum"],
                    adaptation["changelog"],
                    score_delta=red_reward,
                )
                updates.append(self._policy_event("attack", pv.version, pv.changelog))

        if self.encounters.encounter_count % META_INTERVAL == 0:
            self._schedule_meta_optimizer()

        for u in updates:
            if self.on_policy_update:
                await self.on_policy_update(u)

        return {"record_id": record.id, "updates": updates, "red_reward": red_reward, "blue_reward": blue_reward}

    def _policy_event(self, agent: str, version: int, changelog: str) -> dict:
        with span(
            "policy.adapt",
            {"agent": agent, "to_version": version},
        ):
            pass
        return {
            "type": "policy.version",
            "agent": agent,
            "version": version,
            "changelog": changelog,
        }

    def _schedule_meta_optimizer(self) -> None:
        if self._meta_task and not self._meta_task.done():
            return
        self._meta_task = asyncio.create_task(self._run_meta_optimizer())

    async def _run_meta_optimizer(self) -> None:
        if not self.llm:
            return
        recent = self.encounters.last_n_for_meta(5)
        if not recent:
            return
        attack = self.policies.get_attack()
        detector = self.policies.get_detector()
        prompt = f"""Analyze recent fraud firewall encounters and suggest ONE prompt addendum for the agent that lost most.
Attack policy v{attack.version}, detector v{detector.version}.
Recent outcomes: {json.dumps([r.model_dump(mode='json') for r in recent], default=str)[:3000]}
Return JSON only: {{"agent": "attack"|"detector", "prompt_addendum": "...", "focus": "...", "changelog": "..."}}"""
        try:
            raw = await self.llm.chat_completion(
                model=self.judge_model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=256,
            )
            data = json.loads(raw.strip().strip("`").replace("json", "").strip())
            agent = data.get("agent", "attack")
            if agent not in ("attack", "detector"):
                return
            pv = self.policies.bump(
                agent,
                data.get("prompt_addendum", ""),
                data.get("changelog", "LLM meta-optimizer refinement"),
                score_delta=1.0,
            )
            if self.on_policy_update:
                await self.on_policy_update(self._policy_event(agent, pv.version, pv.changelog))
        except Exception as exc:
            logger.debug("Meta-optimizer skipped: %s", exc)
