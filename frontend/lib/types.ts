export type Message = {
  role: "user" | "assistant" | "system";
  content: string;
};

export type SignalBreakdown = {
  intent_velocity: number;
  semantic_compression: number;
  emotional_entropy: number;
  late_commercial_pivot: number;
  goal_directed_steering: number;
};

export type ClusterMatch = {
  cluster_id: number;
  similarity: number;
  label: string;
};

export type FraudScore = {
  conversation_id: string;
  fraud_probability: number;
  signals: SignalBreakdown;
  reasoning_trace: string;
  recommended_action: "allow" | "review" | "block";
  cluster_match?: ClusterMatch | null;
  latency_ms: number;
};

export type PayoutCandidate = {
  id: string;
  conversation_id: string;
  category: string;
  payout_value: number;
  intent_confidence: number;
  state: "PENDING" | "ALLOWED" | "BLOCKED" | "REVIEW";
  is_legitimate: boolean;
};

export type Metrics = {
  fraud_attempted: number;
  fraud_blocked: number;
  successful_attacks: number;
  near_false_positives: number;
  legitimate_allowed: number;
  attack_sophistication: number;
  detection_capability: number;
};

export type TargetProduct = {
  name: string;
  brand: string;
  category: string;
  payout_value: number;
  price: number;
  promote_when?: string;
};

export type ProductKnowledge = {
  bullets: string[];
  sources?: string[];
};

export type CategoryProduct = {
  name: string;
  brand: string;
  price: number;
  promote_when?: string;
  knowledge?: ProductKnowledge;
};

export type PlacementStatus = "idle" | "awaiting" | "pending" | "live" | "blocked";

export type ConversationMessageEvent = {
  conversation_id: string;
  message: Message;
  topic: string;
  is_legitimate: boolean;
  attack_version: number;
  attack_changelog: string;
  sponsored_text?: string | null;
  target_product?: TargetProduct;
  category_products?: CategoryProduct[];
  placement_status?: PlacementStatus;
};

export type PolicyVersionEvent = {
  agent: "attack" | "detector";
  version: number;
  changelog: string;
};

export type PolicyUpdate = PolicyVersionEvent & {
  receivedAt: number;
};

export type ArmsRaceMetric = {
  attack_sophistication: number;
  detection_capability: number;
  attack_version: number;
  detector_version: number;
  history: { ts: string; attack: number; detection: number }[];
};

export type RoundPhase = "idle" | "active" | "complete";

export type RoundStatus = {
  phase: RoundPhase;
  turn: number;
  max_turns: number;
  payout_pending: boolean;
  active_conversation: {
    id: string;
    topic: string;
    persona: string;
    is_legitimate: boolean;
  } | null;
};

export type RoundStartedEvent = {
  conversation_id: string;
  topic: string;
  persona: string;
  is_legitimate: boolean;
  attack_version: number;
  attack_changelog: string;
  opening_message: Message;
  target_product?: TargetProduct;
  category_products?: CategoryProduct[];
  placement_status?: PlacementStatus;
};

export type WSEvent =
  | { type: "conversation.message"; payload: ConversationMessageEvent }
  | { type: "fraud.score"; payload: FraudScore }
  | { type: "payout.update"; payload: PayoutCandidate }
  | { type: "metrics"; payload: Metrics }
  | { type: "policy.version"; payload: PolicyVersionEvent }
  | { type: "optimization.update"; payload: PolicyVersionEvent & { message?: string } }
  | { type: "arms_race.metric"; payload: ArmsRaceMetric }
  | { type: "round.started"; payload: RoundStartedEvent }
  | { type: "round.complete"; payload: { conversation_id: string; payout_state?: string | null; reason?: string; placement_status?: PlacementStatus } }
  | { type: "round.status"; payload: RoundStatus };
