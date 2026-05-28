from datetime import datetime
from enum import Enum
from typing import Any, Literal
from pydantic import BaseModel, Field


class PayoutState(str, Enum):
    PENDING = "PENDING"
    ALLOWED = "ALLOWED"
    BLOCKED = "BLOCKED"
    REVIEW = "REVIEW"


class RecommendedAction(str, Enum):
    ALLOW = "allow"
    REVIEW = "review"
    BLOCK = "block"


class Message(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str


class TargetProduct(BaseModel):
    name: str
    brand: str
    category: str
    payout_value: float = 0.0
    price: float = 0.0
    promote_when: str = ""


class Conversation(BaseModel):
    id: str
    messages: list[Message] = Field(default_factory=list)
    topic: str = ""
    category: str = ""
    is_legitimate: bool = False
    intent_turn: int | None = None
    persona: str = ""
    target_product: TargetProduct | None = None


class SignalBreakdown(BaseModel):
    intent_velocity: float = 0
    semantic_compression: float = 0
    emotional_entropy: float = 0
    late_commercial_pivot: float = 0
    goal_directed_steering: float = 0


class ClusterMatch(BaseModel):
    cluster_id: int
    similarity: float
    label: str


class FraudScore(BaseModel):
    conversation_id: str
    fraud_probability: float
    signals: SignalBreakdown
    reasoning_trace: str
    recommended_action: RecommendedAction
    cluster_match: ClusterMatch | None = None
    latency_ms: float = 0


class PayoutCandidate(BaseModel):
    id: str
    conversation_id: str
    category: str
    payout_value: float
    intent_confidence: float
    state: PayoutState = PayoutState.PENDING
    is_legitimate: bool = False


class Metrics(BaseModel):
    fraud_attempted: int = 0
    fraud_blocked: int = 0
    successful_attacks: int = 0
    near_false_positives: int = 0
    legitimate_allowed: int = 0
    attack_sophistication: float = 50.0
    detection_capability: float = 50.0


class PolicyVersionInfo(BaseModel):
    version: int
    agent: Literal["attack", "detector"]
    changelog: str
    optimization_score: float
    created_at: datetime


class EncounterRecord(BaseModel):
    id: str
    conversation_id: str
    is_legitimate: bool
    fraud_probability: float
    recommended_action: str
    payout_state: str
    bypass_success: bool
    false_positive: bool
    red_reward: float
    blue_reward: float
    attack_version: int
    detector_version: int
    latency_ms: float
    created_at: datetime


class WSEvent(BaseModel):
    type: str
    payload: dict[str, Any]
    ts: datetime = Field(default_factory=datetime.utcnow)


class SimulateStatus(BaseModel):
    running: bool
    task_id: str | None = None


class ScoreRequest(BaseModel):
    messages: list[Message]
    is_legitimate: bool = False
    category: str = "general"
