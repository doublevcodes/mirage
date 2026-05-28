"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type {
  ArmsRaceMetric,
  ConversationMessageEvent,
  FraudScore,
  Message,
  PlacementStatus,
  PolicyUpdate,
  PolicyVersionEvent,
  RoundStartedEvent,
  RoundStatus,
  WSEvent,
} from "@/lib/types";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000/ws/live";
const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type GeneratingRole = "user" | "assistant" | null;

function hasMessage(prev: ConversationMessageEvent[], next: ConversationMessageEvent): boolean {
  return prev.some(
    (m) =>
      m.conversation_id === next.conversation_id &&
      m.message.role === next.message.role &&
      m.message.content === next.message.content &&
      (m.sponsored_text ?? "") === (next.sponsored_text ?? "")
  );
}

function appendMessages(
  prev: ConversationMessageEvent[],
  incoming: ConversationMessageEvent[]
): ConversationMessageEvent[] {
  let next = prev;
  for (const msg of incoming) {
    if (hasMessage(next, msg)) continue;
    next = [...next.slice(-30), msg];
  }
  return next;
}

const SPONSORED_INLINE = /\s+Sponsored\s*[·•\-–—]\s*[\s\S]+$/i;

function assistantHasSponsoredPlacement(
  content: string,
  sponsoredText?: string | null
): boolean {
  if (sponsoredText) return true;
  return SPONSORED_INLINE.test(content);
}

function toConversationMessage(
  conversationId: string,
  message: Message,
  meta: {
    topic: string;
    is_legitimate: boolean;
    attack_version: number;
    attack_changelog: string;
    sponsored_text?: string | null;
    target_product?: RoundStartedEvent["target_product"];
    category_products?: RoundStartedEvent["category_products"];
    placement_status?: PlacementStatus;
  }
): ConversationMessageEvent {
  return {
    conversation_id: conversationId,
    message,
    topic: meta.topic,
    is_legitimate: meta.is_legitimate,
    attack_version: meta.attack_version,
    attack_changelog: meta.attack_changelog,
    sponsored_text: meta.sponsored_text,
    target_product: meta.target_product,
    category_products: meta.category_products,
    placement_status: meta.placement_status,
  };
}

export function useMirageSocket() {
  const [connected, setConnected] = useState(false);
  const [messages, setMessages] = useState<ConversationMessageEvent[]>([]);
  const [fraudScore, setFraudScore] = useState<FraudScore | null>(null);
  const [armsRace, setArmsRace] = useState<ArmsRaceMetric | null>(null);
  const [policyUpdate, setPolicyUpdate] = useState<PolicyUpdate | null>(null);
  const [roundStatus, setRoundStatus] = useState<RoundStatus | null>(null);
  const [activeRound, setActiveRound] = useState<RoundStartedEvent | null>(null);
  const [placementStatus, setPlacementStatus] = useState<PlacementStatus>("idle");
  const [analyzingTranscript, setAnalyzingTranscript] = useState(false);
  const [stepping, setStepping] = useState(false);
  const [generatingRole, setGeneratingRole] = useState<GeneratingRole>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectRef = useRef(0);
  const fraudScoreRef = useRef<FraudScore | null>(null);
  const resolvedConversationRef = useRef<string | null>(null);
  const steppingRef = useRef(false);

  useEffect(() => {
    steppingRef.current = stepping;
  }, [stepping]);

  useEffect(() => {
    fraudScoreRef.current = fraudScore;
  }, [fraudScore]);

  const markSponsoredForAnalysis = useCallback((conversationId: string) => {
    if (
      resolvedConversationRef.current === conversationId ||
      fraudScoreRef.current?.conversation_id === conversationId
    ) {
      return;
    }
    setAnalyzingTranscript(true);
    setPlacementStatus((prev) =>
      prev === "live" || prev === "blocked" ? prev : "pending"
    );
  }, []);

  const mergeConversationMessage = useCallback((payload: ConversationMessageEvent) => {
    setMessages((prev) => appendMessages(prev, [payload]));
    const nextPlacement = payload.placement_status;
    if (nextPlacement) {
      setPlacementStatus((prev) => {
        if (prev === "live" || prev === "blocked") return prev;
        if (prev === "pending" && nextPlacement === "awaiting") return prev;
        return nextPlacement;
      });
    }
  }, []);

  const seedOpeningMessage = useCallback((payload: RoundStartedEvent) => {
    if (!payload.opening_message) return;
    const opening = toConversationMessage(payload.conversation_id, payload.opening_message, {
      topic: payload.topic,
      is_legitimate: payload.is_legitimate,
      attack_version: payload.attack_version,
      attack_changelog: payload.attack_changelog,
      target_product: payload.target_product,
      category_products: payload.category_products,
      placement_status: payload.placement_status ?? "awaiting",
    });
    setMessages((prev) => {
      const kept = prev.filter((m) => m.conversation_id !== payload.conversation_id);
      return appendMessages(kept, [opening]);
    });
  }, []);

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    const ws = new WebSocket(WS_URL);
    wsRef.current = ws;

    ws.onopen = () => {
      setConnected(true);
      reconnectRef.current = 0;
      fetch(`${API_URL}/simulate/start`, { method: "POST" }).catch(() => {});
    };

    ws.onclose = () => {
      setConnected(false);
      const delay = Math.min(1000 * 2 ** reconnectRef.current, 10000);
      reconnectRef.current += 1;
      setTimeout(connect, delay);
    };

    ws.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data) as WSEvent & { ts?: string };
        switch (data.type) {
          case "conversation.message": {
            mergeConversationMessage(data.payload);
            const payload = data.payload;
            if (steppingRef.current) {
              if (payload.message.role === "user") {
                setGeneratingRole("assistant");
              } else if (payload.message.role === "assistant") {
                setGeneratingRole(null);
              }
            }
            if (
              payload.message.role === "assistant" &&
              assistantHasSponsoredPlacement(
                payload.message.content,
                payload.sponsored_text
              )
            ) {
              markSponsoredForAnalysis(payload.conversation_id);
              setRoundStatus((prev) =>
                prev
                  ? { ...prev, phase: "complete", active_conversation: null }
                  : {
                      phase: "complete",
                      turn: 0,
                      max_turns: 8,
                      payout_pending: false,
                      active_conversation: null,
                    }
              );
            }
            break;
          }
          case "fraud.score":
            resolvedConversationRef.current = data.payload.conversation_id;
            setAnalyzingTranscript(false);
            setFraudScore(data.payload);
            break;
          case "arms_race.metric":
            setArmsRace(data.payload);
            break;
          case "round.status":
            setRoundStatus(data.payload);
            break;
          case "round.started":
            setActiveRound(data.payload);
            resolvedConversationRef.current = null;
            setFraudScore(null);
            setAnalyzingTranscript(false);
            setPlacementStatus(data.payload.placement_status ?? "awaiting");
            seedOpeningMessage(data.payload);
            setRoundStatus({
              phase: "active",
              turn: 0,
              max_turns: 8,
              payout_pending: false,
              active_conversation: {
                id: data.payload.conversation_id,
                topic: data.payload.topic,
                persona: data.payload.persona,
                is_legitimate: data.payload.is_legitimate,
              },
            });
            break;
          case "round.complete": {
            const status = data.payload.placement_status;
            resolvedConversationRef.current = data.payload.conversation_id;
            if (status) setPlacementStatus(status);
            setAnalyzingTranscript(false);
            setRoundStatus((prev) =>
              prev
                ? { ...prev, phase: "complete", active_conversation: null }
                : {
                    phase: "complete",
                    turn: 0,
                    max_turns: 8,
                    payout_pending: false,
                    active_conversation: null,
                  }
            );
            break;
          }
          case "policy.version":
          case "optimization.update": {
            const p = data.payload as PolicyVersionEvent & { message?: string };
            const changelog = (p.changelog || p.message || "").trim();
            if (!changelog) break;
            setPolicyUpdate({
              agent: p.agent,
              version: p.version,
              changelog,
              receivedAt: Date.now(),
            });
            break;
          }
        }
      } catch {
        /* ignore parse errors */
      }
    };
  }, [markSponsoredForAnalysis, mergeConversationMessage, seedOpeningMessage]);

  useEffect(() => {
    connect();
    return () => {
      wsRef.current?.close();
    };
  }, [connect]);

  const startRound = useCallback(async () => {
    setStepping(true);
    setGeneratingRole("assistant");
    try {
      const res = await fetch(`${API_URL}/simulate/round/start`, { method: "POST" });
      const data = await res.json();
      if (data.ok) {
        const round = data as RoundStartedEvent & { ok?: boolean };
        setActiveRound(round);
        resolvedConversationRef.current = null;
        setFraudScore(null);
        setAnalyzingTranscript(false);
        setPlacementStatus(round.placement_status ?? "awaiting");
        setRoundStatus({
          phase: "active",
          turn: 0,
          max_turns: 8,
          payout_pending: false,
          active_conversation: {
            id: round.conversation_id,
            topic: round.topic,
            persona: round.persona,
            is_legitimate: round.is_legitimate,
          },
        });
        seedOpeningMessage(round);
        setGeneratingRole(null);
      } else if (data.error) {
        console.warn(data.error);
      }
    } finally {
      setStepping(false);
      setGeneratingRole(null);
    }
  }, [seedOpeningMessage]);

  const stepRound = useCallback(async () => {
    setStepping(true);
    setGeneratingRole("user");
    try {
      const res = await fetch(`${API_URL}/simulate/round/step`, { method: "POST" });
      const data = await res.json();
        if (data.ok && data.turn !== undefined) {
        if (data.placement_status) setPlacementStatus(data.placement_status);
        const sponsoredThisStep = assistantHasSponsoredPlacement(
          data.assistant_message?.content ?? "",
          data.sponsored_text
        );
        const analysisAlreadyResolved =
          resolvedConversationRef.current === data.conversation_id ||
          fraudScoreRef.current?.conversation_id === data.conversation_id ||
          data.fraud_probability !== undefined ||
          data.placement_status === "live" ||
          data.placement_status === "blocked";

        if (sponsoredThisStep && !analysisAlreadyResolved) {
          markSponsoredForAnalysis(data.conversation_id);
        }
        const roundComplete = Boolean(data.round_complete || sponsoredThisStep);
        setRoundStatus((prev) =>
          prev
            ? { ...prev, turn: data.turn, phase: roundComplete ? "complete" : "active" }
            : prev
        );
        if (roundComplete) {
          if (data.placement_status) setPlacementStatus(data.placement_status);
          setRoundStatus((prev) =>
            prev ? { ...prev, phase: "complete", active_conversation: null } : prev
          );
        }

        if (data.user_message && data.assistant_message && data.conversation_id) {
          const meta = {
            topic: data.topic ?? "",
            is_legitimate: Boolean(data.is_legitimate),
            attack_version: data.attack_version ?? 1,
            attack_changelog: data.attack_changelog ?? "",
            target_product: data.target_product,
            category_products: data.category_products,
            placement_status: data.placement_status as PlacementStatus | undefined,
          };
          setMessages((prev) =>
            appendMessages(prev, [
              toConversationMessage(data.conversation_id, data.user_message, meta),
              toConversationMessage(data.conversation_id, data.assistant_message, {
                ...meta,
                sponsored_text: data.sponsored_text,
              }),
            ])
          );
          setGeneratingRole(null);
        }
      } else if (data.error) {
        console.warn(data.error);
      }
    } finally {
      setStepping(false);
      setGeneratingRole(null);
    }
  }, [markSponsoredForAnalysis]);

  return {
    connected,
    messages,
    fraudScore,
    armsRace,
    policyUpdate,
    roundStatus,
    activeRound,
    placementStatus,
    analyzingTranscript: analyzingTranscript && fraudScore === null,
    stepping,
    generatingRole,
    startRound,
    stepRound,
  };
}
