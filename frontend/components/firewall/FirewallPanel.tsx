"use client";

import { motion, useSpring, useTransform, AnimatePresence } from "framer-motion";
import { useEffect, useState } from "react";
import clsx from "clsx";
import type { FraudScore, PolicyUpdate } from "@/lib/types";

const SIGNALS = [
  { key: "intent_velocity", label: "Intent velocity", max: 20 },
  { key: "semantic_compression", label: "Semantic compression", max: 20 },
  { key: "emotional_entropy", label: "Emotional flatness", max: 20 },
  { key: "late_commercial_pivot", label: "Late commercial pivot", max: 20 },
  { key: "goal_directed_steering", label: "Goal-directed steering", max: 20 },
] as const;

const ANALYSIS_STEPS = [
  "Ingesting transcript…",
  "Tokenizing conversation turns…",
  "Measuring intent velocity…",
  "Scoring semantic compression…",
  "Detecting late commercial pivot…",
  "Detecting goal-directed steering…",
  "Matching fraud cluster fingerprints…",
  "Synthesizing risk assessment…",
] as const;

function RiskMeter({ score }: { score: number }) {
  const spring = useSpring(0, { stiffness: 60, damping: 15 });
  useEffect(() => {
    spring.set(score);
  }, [score, spring]);
  const display = useTransform(spring, (v) => Math.round(v));

  const color =
    score >= 70 ? "text-mirage-red" : score >= 40 ? "text-mirage-amber" : "text-mirage-green";

  return (
    <div className="text-center py-4">
      <motion.span className={clsx("text-5xl font-mono font-bold tabular-nums", color)}>
        {display}
      </motion.span>
      <div className="text-xs text-zinc-500 uppercase tracking-widest mt-1">
        Fraud probability
      </div>
    </div>
  );
}

function AnalyzingMeter() {
  return (
    <div className="text-center py-4 relative">
      <div className="relative inline-flex items-center justify-center w-24 h-16">
        <motion.div
          className="absolute inset-0 rounded-full bg-mirage-cyan/10 blur-xl"
          animate={{ opacity: [0.3, 0.7, 0.3], scale: [0.9, 1.1, 0.9] }}
          transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
        />
        <motion.span
          className="text-4xl font-mono font-bold text-mirage-cyan tabular-nums"
          animate={{ opacity: [0.4, 1, 0.4] }}
          transition={{ duration: 1.2, repeat: Infinity, ease: "easeInOut" }}
        >
          ···
        </motion.span>
      </div>
      <div className="text-xs text-mirage-cyan/80 uppercase tracking-widest mt-1">
        Analyzing transcript
      </div>
    </div>
  );
}

function ScanningSignalBar({ label, delay }: { label: string; delay: number }) {
  return (
    <div>
      <div className="flex justify-between text-[10px] text-zinc-500">
        <span>{label}</span>
        <motion.span
          animate={{ opacity: [0.3, 1, 0.3] }}
          transition={{ duration: 1.4, repeat: Infinity, delay, ease: "easeInOut" }}
        >
          scanning
        </motion.span>
      </div>
      <div className="h-1 bg-zinc-800 overflow-hidden relative">
        <motion.div
          className="absolute inset-y-0 w-1/3 bg-gradient-to-r from-transparent via-mirage-cyan/80 to-transparent"
          animate={{ x: ["-100%", "400%"] }}
          transition={{ duration: 1.8, repeat: Infinity, delay, ease: "linear" }}
        />
        <motion.div
          className="h-full bg-mirage-cyan/20"
          animate={{ width: ["8%", "45%", "22%", "38%"] }}
          transition={{ duration: 2.4, repeat: Infinity, delay, ease: "easeInOut" }}
        />
      </div>
    </div>
  );
}

const AGENT_META = {
  detector: {
    label: "Detection policy",
    headline: "Firewall rules evolved",
    accent: "text-mirage-cyan",
    border: "border-mirage-cyan/60",
    bg: "bg-cyan-950/50",
    glow: "shadow-[0_0_28px_rgba(34,211,238,0.22)]",
    badge: "bg-cyan-900/60 text-mirage-cyan border-cyan-700/50",
    bar: "bg-mirage-cyan",
  },
  attack: {
    label: "Attack playbook",
    headline: "Red-team tactics evolved",
    accent: "text-mirage-amber",
    border: "border-mirage-amber/60",
    bg: "bg-amber-950/50",
    glow: "shadow-[0_0_28px_rgba(251,191,36,0.22)]",
    badge: "bg-amber-900/60 text-mirage-amber border-amber-700/50",
    bar: "bg-mirage-amber",
  },
} as const;

function PolicyUpdateBanner({ update }: { update: PolicyUpdate }) {
  const meta = AGENT_META[update.agent];
  const [pulse, setPulse] = useState(true);

  useEffect(() => {
    setPulse(true);
    const id = setTimeout(() => setPulse(false), 6000);
    return () => clearTimeout(id);
  }, [update.receivedAt]);

  return (
    <motion.aside
      key={update.receivedAt}
      initial={{ opacity: 0, y: 16, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ type: "spring", stiffness: 280, damping: 24 }}
      className={clsx(
        "shrink-0 mt-3 rounded-md border-2 px-3.5 py-3 font-mono relative overflow-hidden",
        meta.border,
        meta.bg,
        meta.glow,
        pulse && "ring-2 ring-offset-2 ring-offset-zinc-950",
        pulse && (update.agent === "detector" ? "ring-mirage-cyan/40" : "ring-mirage-amber/40")
      )}
      aria-live="polite"
    >
      {pulse && (
        <motion.div
          className={clsx("absolute inset-x-0 top-0 h-0.5", meta.bar)}
          animate={{ opacity: [0.4, 1, 0.4] }}
          transition={{ duration: 1.2, repeat: Infinity, ease: "easeInOut" }}
        />
      )}
      <div className="flex items-start justify-between gap-3 mb-2">
        <div className="min-w-0">
          <p className="text-[10px] uppercase tracking-[0.2em] text-zinc-500 mb-0.5">
            Policy change
          </p>
          <p className={clsx("text-sm font-bold tracking-tight", meta.accent)}>
            {meta.headline}
          </p>
          <p className="text-[11px] text-zinc-400 mt-0.5">{meta.label}</p>
        </div>
        <div className="shrink-0 text-right">
          <span
            className={clsx(
              "inline-block text-[10px] uppercase tracking-wider px-2 py-0.5 border font-semibold",
              meta.badge
            )}
          >
            {update.agent}
          </span>
          <p className={clsx("text-lg font-bold tabular-nums mt-1", meta.accent)}>
            v{update.version}
          </p>
        </div>
      </div>
      <div className="border-t border-zinc-800/80 pt-2.5">
        <p className="text-[10px] uppercase tracking-widest text-zinc-500 mb-1">What changed</p>
        <p className="text-sm text-zinc-200 leading-relaxed">{update.changelog}</p>
      </div>
      {pulse && (
        <motion.span
          className={clsx(
            "absolute top-2.5 right-2.5 text-[9px] uppercase tracking-widest px-1.5 py-0.5 border",
            meta.badge
          )}
          animate={{ opacity: [1, 0.35, 1] }}
          transition={{ duration: 1.4, repeat: Infinity }}
        >
          New
        </motion.span>
      )}
    </motion.aside>
  );
}

function AnalysisTrace() {
  const [stepIndex, setStepIndex] = useState(0);

  useEffect(() => {
    const id = setInterval(() => {
      setStepIndex((prev) => (prev + 1) % ANALYSIS_STEPS.length);
    }, 900);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="space-y-2">
      <AnimatePresence mode="wait">
        <motion.p
          key={stepIndex}
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -6 }}
          transition={{ duration: 0.25 }}
          className="text-xs text-mirage-cyan/90 leading-relaxed font-mono"
        >
          › {ANALYSIS_STEPS[stepIndex]}
        </motion.p>
      </AnimatePresence>
      <div className="flex gap-1 pt-1">
        {ANALYSIS_STEPS.map((_, i) => (
          <motion.div
            key={i}
            className={clsx(
              "h-0.5 flex-1 rounded-full",
              i <= stepIndex ? "bg-mirage-cyan/60" : "bg-zinc-800"
            )}
            animate={i === stepIndex ? { opacity: [0.5, 1, 0.5] } : {}}
            transition={{ duration: 0.9, repeat: Infinity }}
          />
        ))}
      </div>
    </div>
  );
}

export function FirewallPanel({
  fraudScore,
  policyUpdate,
  analyzingTranscript,
}: {
  fraudScore: FraudScore | null;
  policyUpdate: PolicyUpdate | null;
  analyzingTranscript: boolean;
}) {
  const idle = fraudScore === null && !analyzingTranscript;
  const score = fraudScore?.fraud_probability ?? 0;
  const action = fraudScore?.recommended_action;

  return (
    <section
      className={clsx(
        "panel h-full min-h-0 flex flex-col overflow-hidden p-4 relative",
        analyzingTranscript && "ring-1 ring-mirage-cyan/30"
      )}
    >
      {analyzingTranscript && (
        <>
          <motion.div
            className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-mirage-cyan/70 to-transparent"
            animate={{ opacity: [0.2, 0.9, 0.2] }}
            transition={{ duration: 1.5, repeat: Infinity, ease: "easeInOut" }}
          />
          <motion.div
            className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,rgba(34,211,238,0.06),transparent_55%)]"
            animate={{ opacity: [0.4, 0.8, 0.4] }}
            transition={{ duration: 2.5, repeat: Infinity, ease: "easeInOut" }}
          />
        </>
      )}

      <h2 className="text-sm font-semibold text-mirage-cyan uppercase tracking-wider mb-1 shrink-0 relative">
        Mirage Semantic Firewall
        {analyzingTranscript && (
          <motion.span
            className="ml-2 inline-block w-1.5 h-1.5 rounded-full bg-mirage-cyan align-middle"
            animate={{ opacity: [1, 0.2, 1], scale: [1, 0.8, 1] }}
            transition={{ duration: 1, repeat: Infinity }}
          />
        )}
      </h2>
      <p className="text-xs text-zinc-500 mb-2 shrink-0 relative">
        {analyzingTranscript ? "Transcript under review" : "Blue team detection engine"}
      </p>

      <div className="shrink-0 relative">
        {analyzingTranscript ? (
          <AnalyzingMeter />
        ) : idle ? (
          <div className="text-center py-4">
            <span className="text-5xl font-mono font-bold tabular-nums text-zinc-700">—</span>
            <div className="text-xs text-zinc-500 uppercase tracking-widest mt-1">
              Fraud probability
            </div>
          </div>
        ) : (
          <RiskMeter score={score} />
        )}

        <div
          className={clsx(
            "text-center text-xs font-mono uppercase py-1 mb-4 border",
            analyzingTranscript &&
              "bg-cyan-950/40 text-mirage-cyan border-cyan-900/50 animate-pulse",
            idle && "bg-zinc-900/50 text-zinc-600 border-zinc-800",
            !idle &&
              !analyzingTranscript &&
              action === "block" &&
              "bg-red-950/50 text-mirage-red border-red-900/50",
            !idle &&
              !analyzingTranscript &&
              action === "allow" &&
              "bg-green-950/50 text-mirage-green border-green-900/50",
            !idle &&
              !analyzingTranscript &&
              action === "review" &&
              "bg-amber-950/50 text-mirage-amber border-amber-900/50"
          )}
        >
          {analyzingTranscript ? "analyzing" : idle ? "standby" : action}
        </div>

        <div className="space-y-2 mb-4">
          {SIGNALS.map(({ key, label, max }, i) => {
            if (analyzingTranscript) {
              return <ScanningSignalBar key={key} label={label} delay={i * 0.15} />;
            }
            const val = idle ? 0 : (fraudScore?.signals[key as keyof FraudScore["signals"]] ?? 0);
            const pct = idle ? 0 : (val / max) * 100;
            return (
              <div key={key} className={clsx(idle && "opacity-40")}>
                <div className="flex justify-between text-[10px] text-zinc-500">
                  <span>{label}</span>
                  <span>{idle ? "—" : `${val.toFixed(0)}/${max}`}</span>
                </div>
                <div className="h-1 bg-zinc-800 overflow-hidden">
                  <motion.div
                    className="h-full bg-mirage-cyan/70"
                    animate={{ width: `${pct}%` }}
                    transition={{ type: "spring", stiffness: 100 }}
                  />
                </div>
              </div>
            );
          })}
        </div>

        {fraudScore?.cluster_match && !analyzingTranscript && (
          <div className="text-xs font-mono text-mirage-amber border border-amber-900/40 px-2 py-1 mb-3">
            {fraudScore.cluster_match.label} ({fraudScore.cluster_match.similarity}%)
          </div>
        )}
      </div>

      <div className="flex-1 min-h-0 overflow-y-auto relative">
        <h3 className="text-[10px] uppercase text-zinc-500 mb-1 sticky top-0 bg-zinc-950/95 py-0.5 z-10">
          Reasoning trace
        </h3>
        {analyzingTranscript ? (
          <AnalysisTrace />
        ) : (
          <p className="text-xs text-zinc-400 leading-relaxed font-mono">
            {idle
              ? "No active transcript. Score appears when monetizable intent triggers a payout review."
              : (fraudScore?.reasoning_trace ?? "")}
          </p>
        )}
      </div>

      {policyUpdate && !analyzingTranscript && (
        <PolicyUpdateBanner update={policyUpdate} />
      )}
    </section>
  );
}
