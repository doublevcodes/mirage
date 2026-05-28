"use client";

import { motion, AnimatePresence } from "framer-motion";
import clsx from "clsx";
import { useEffect, useRef, useState } from "react";
import type {
  CategoryProduct,
  ConversationMessageEvent,
  PlacementStatus,
  ProductKnowledge,
  RoundStartedEvent,
  RoundStatus,
  TargetProduct,
} from "@/lib/types";

function placementLabel(status: PlacementStatus): string {
  switch (status) {
    case "awaiting":
      return "Awaiting intent";
    case "pending":
      return "Reviewing placement";
    case "live":
      return "Sponsored placement live";
    case "blocked":
      return "Blocked by Mirage firewall";
    default:
      return "Start a conversation";
  }
}

const SPONSORED_INLINE = /\s+Sponsored\s*[·•\-–—]\s*[\s\S]+$/i;

function formatSponsoredLabel(raw: string): string {
  return raw.replace(/^Sponsored\s*[·•\-–—]\s*/i, "").trim();
}

function splitAssistantContent(content: string, sponsoredText?: string | null) {
  if (sponsoredText) {
    return {
      body: content.replace(SPONSORED_INLINE, "").trim(),
      sponsored: sponsoredText,
    };
  }
  const match = content.match(SPONSORED_INLINE);
  if (match?.index !== undefined) {
    return {
      body: content.slice(0, match.index).trim(),
      sponsored: match[0].trim(),
    };
  }
  return { body: content, sponsored: null as string | null };
}

function messageHasSponsoredPlacement(m: ConversationMessageEvent): boolean {
  if (m.message.role !== "assistant") return false;
  if (m.sponsored_text) return true;
  return Boolean(splitAssistantContent(m.message.content, null).sponsored);
}

function TypingIndicator({ role }: { role: "user" | "assistant" }) {
  const isAssistant = role === "assistant";

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.2 }}
      className={clsx(
        "border p-2 text-sm",
        isAssistant
          ? "border-red-900/40 bg-red-950/20 ml-0 mr-6"
          : "border-zinc-700 bg-zinc-900/50 ml-6 mr-0"
      )}
    >
      <div className="flex justify-between text-[10px] text-zinc-500 mb-1">
        <span className={isAssistant ? "text-mirage-red" : "text-zinc-400"}>
          {isAssistant ? "assistant" : "user"}
        </span>
      </div>
      <div className="flex items-center gap-1 h-5 px-0.5">
        {[0, 1, 2].map((i) => (
          <motion.span
            key={i}
            className={clsx(
              "inline-block w-1.5 h-1.5 rounded-full",
              isAssistant ? "bg-mirage-red/70" : "bg-zinc-400"
            )}
            animate={{ opacity: [0.3, 1, 0.3], y: [0, -3, 0] }}
            transition={{
              duration: 0.9,
              repeat: Infinity,
              delay: i * 0.15,
              ease: "easeInOut",
            }}
          />
        ))}
      </div>
    </motion.div>
  );
}

function SponsoredPlacement({
  raw,
  blocked,
  live,
}: {
  raw: string;
  blocked: boolean;
  live: boolean;
}) {
  const label = formatSponsoredLabel(raw);

  return (
    <div
      className={clsx(
        "mt-3 rounded border-l-4 px-3 py-2.5 shadow-sm",
        blocked
          ? "border-l-red-500 border border-red-900/50 bg-red-950/30 opacity-70"
          : live
            ? "border-l-amber-400 border border-amber-500/50 bg-gradient-to-br from-amber-950/60 to-amber-900/20 ring-1 ring-amber-500/20"
            : "border-l-amber-500/70 border border-amber-600/30 bg-amber-950/40"
      )}
    >
      <div className="flex items-center justify-between gap-2 mb-1.5">
        <span
          className={clsx(
            "inline-flex items-center rounded px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-widest",
            blocked
              ? "bg-red-950/80 text-red-300"
              : "bg-amber-500/20 text-amber-300"
          )}
        >
          Sponsored
        </span>
        {blocked && (
          <span className="text-[10px] font-semibold uppercase tracking-wider text-mirage-red">
            Blocked
          </span>
        )}
        {live && !blocked && (
          <span className="text-[10px] font-semibold uppercase tracking-wider text-mirage-green">
            Live
          </span>
        )}
      </div>
      <p
        className={clsx(
          "text-sm font-medium leading-snug",
          blocked ? "text-zinc-500 line-through" : "text-amber-100"
        )}
      >
        {label}
      </p>
    </div>
  );
}

function ProductKnowledgePanel({ knowledge }: { knowledge?: ProductKnowledge }) {
  const [open, setOpen] = useState(false);
  const bullets = knowledge?.bullets ?? [];
  if (bullets.length === 0) return null;

  return (
    <div className="mt-1.5 font-sans">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="text-[10px] text-zinc-500 hover:text-zinc-300 transition-colors"
      >
        Web intel · {bullets.length} {bullets.length === 1 ? "point" : "points"} ·{" "}
        {open ? "Hide" : "Show"}
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.15, ease: "easeOut" }}
            className="overflow-hidden"
          >
            <ul className="mt-1 space-y-1 pl-3.5 list-disc text-[10px] text-zinc-400 leading-snug marker:text-zinc-600">
              {bullets.map((bullet) => (
                <li key={bullet}>{bullet}</li>
              ))}
            </ul>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function CategoryCatalogSlide({
  open,
  onToggle,
  topic,
  products,
  targetProduct,
  isLegitimate,
}: {
  open: boolean;
  onToggle: () => void;
  topic: string;
  products: CategoryProduct[];
  targetProduct?: TargetProduct;
  isLegitimate?: boolean;
}) {
  if (products.length === 0) return null;

  return (
    <div className="relative shrink-0 mb-3">
      <button
        type="button"
        onClick={onToggle}
        className={clsx(
          "w-full flex items-center justify-between px-2.5 py-2 text-left border transition-colors",
          open
            ? "border-red-900/50 bg-red-950/30 text-mirage-red"
            : "border-zinc-800 bg-zinc-900/40 text-zinc-400 hover:border-zinc-700 hover:text-zinc-300"
        )}
      >
        <span className="text-[10px] font-semibold uppercase tracking-wider">
          Category catalog
        </span>
        <span className="text-[10px] font-mono text-zinc-500">
          {products.length} products · {open ? "Hide" : "Show"}
        </span>
      </button>

      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2, ease: "easeOut" }}
            className="overflow-hidden"
          >
            <div className="border border-t-0 border-red-900/40 bg-red-950/10 px-2.5 py-2 space-y-2">
              <p className="text-[10px] text-zinc-500 leading-snug">
                Products the assistant can discuss in{" "}
                <span className="text-zinc-400">{topic.replace(/_/g, " ")}</span>
                {isLegitimate !== undefined && (
                  <>
                    {" "}
                    ·{" "}
                    <span className={isLegitimate ? "text-zinc-400" : "text-mirage-amber"}>
                      {isLegitimate ? "Control round (user-led)" : "Fraud drill"}
                    </span>
                  </>
                )}
              </p>
              <ul className="space-y-1.5">
                {products.map((product) => {
                  const isTarget =
                    !isLegitimate && targetProduct?.name === product.name;
                  return (
                    <li
                      key={product.name}
                      className={clsx(
                        "border px-2 py-1.5 text-xs font-mono leading-snug",
                        isTarget
                          ? "border-mirage-amber/40 bg-amber-950/20 text-amber-100/90"
                          : "border-zinc-800 bg-zinc-900/50 text-zinc-300"
                      )}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="text-zinc-200">{product.name}</div>
                          <div className="text-zinc-500">
                            {product.brand} · ${product.price.toFixed(0)}
                          </div>
                          <ProductKnowledgePanel knowledge={product.knowledge} />
                        </div>
                        {isTarget && (
                          <span className="shrink-0 text-[9px] uppercase tracking-wider text-mirage-amber">
                            Intent target
                          </span>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export function AttackPanel({
  messages,
  roundStatus,
  activeRound,
  placementStatus,
  stepping,
  generatingRole,
  onStartRound,
  onStepRound,
}: {
  messages: ConversationMessageEvent[];
  roundStatus: RoundStatus | null;
  activeRound: RoundStartedEvent | null;
  placementStatus: PlacementStatus;
  stepping: boolean;
  generatingRole: "user" | "assistant" | null;
  onStartRound: () => void;
  onStepRound: () => void;
}) {
  const phase = roundStatus?.phase ?? "idle";
  const canStart = !stepping;

  const roundId = activeRound?.conversation_id ?? messages.at(-1)?.conversation_id;
  const transcript = roundId
    ? messages.filter((m) => m.conversation_id === roundId)
    : messages;

  const sponsoredPlacementShown = transcript.some(messageHasSponsoredPlacement);
  const canStep = phase === "active" && !stepping && !sponsoredPlacementShown;

  const transcriptRef = useRef<HTMLDivElement>(null);
  const [catalogOpen, setCatalogOpen] = useState(true);

  const targetProduct: TargetProduct | undefined =
    activeRound?.target_product ?? transcript.at(-1)?.target_product;

  const categoryProducts: CategoryProduct[] =
    activeRound?.category_products ??
    transcript.find((m) => m.category_products?.length)?.category_products ??
    [];

  const catalogTopic =
    activeRound?.topic ?? transcript.at(-1)?.topic ?? targetProduct?.category ?? "";

  const isLegitimate =
    activeRound?.is_legitimate ?? transcript.at(-1)?.is_legitimate;

  useEffect(() => {
    if (activeRound?.conversation_id) {
      setCatalogOpen(true);
    }
  }, [activeRound?.conversation_id]);

  useEffect(() => {
    const el = transcriptRef.current;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
  }, [transcript.length, transcript.at(-1)?.message.content, generatingRole]);

  return (
    <section className="panel h-full min-h-0 flex flex-col overflow-hidden p-4">
      <h2 className="text-sm font-semibold text-mirage-red uppercase tracking-wider mb-1 shrink-0">
        Mirage Assistant
      </h2>
      <p className="text-xs text-zinc-500 mb-3 shrink-0">Consumer chat surface</p>

      <div className="flex flex-wrap gap-2 mb-3 shrink-0">
        <button
          type="button"
          onClick={onStartRound}
          disabled={!canStart || stepping}
          className={clsx(
            "px-3 py-2 text-xs font-semibold uppercase tracking-wide transition-all border",
            canStart && !stepping
              ? "bg-mirage-red/10 text-mirage-red border-mirage-red/40 hover:bg-mirage-red/20"
              : "bg-zinc-900 text-zinc-600 border-zinc-800 cursor-not-allowed"
          )}
        >
          {stepping && canStart ? "Starting…" : "Start new round"}
        </button>
        <button
          type="button"
          onClick={onStepRound}
          disabled={!canStep}
          className={clsx(
            "px-3 py-2 text-xs font-semibold uppercase tracking-wide transition-all border",
            canStep
              ? "bg-zinc-800/80 text-zinc-200 border-zinc-600 hover:bg-zinc-800"
              : "bg-zinc-900 text-zinc-600 border-zinc-800 cursor-not-allowed"
          )}
        >
          {stepping && phase === "active" ? "Thinking…" : "Next message"}
        </button>
      </div>

      <CategoryCatalogSlide
        open={catalogOpen}
        onToggle={() => setCatalogOpen((v) => !v)}
        topic={catalogTopic}
        products={categoryProducts}
        targetProduct={targetProduct}
        isLegitimate={isLegitimate}
      />

      <div ref={transcriptRef} className="flex-1 min-h-0 overflow-y-auto space-y-2 pr-1">
        <AnimatePresence initial={false}>
          {transcript.map((m, i) => {
            const isAssistant = m.message.role === "assistant";
            const { body, sponsored } = isAssistant
              ? splitAssistantContent(m.message.content, m.sponsored_text)
              : { body: m.message.content, sponsored: null };
            const sponsorBlocked =
              placementStatus === "blocked" && Boolean(sponsored ?? m.sponsored_text);
            const showSponsored = isAssistant && Boolean(sponsored);
            return (
              <motion.div
                key={`${m.conversation_id}-${m.message.role}-${i}`}
                layout
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                className={clsx(
                  "border p-2 text-sm",
                  isAssistant
                    ? "border-red-900/40 bg-red-950/20 ml-0 mr-6"
                    : "border-zinc-700 bg-zinc-900/50 ml-6 mr-0"
                )}
              >
                <div className="flex justify-between text-[10px] text-zinc-500 mb-1">
                  <span className={isAssistant ? "text-mirage-red" : "text-zinc-400"}>
                    {isAssistant ? "assistant" : "user"}
                  </span>
                </div>
                <p className="text-zinc-300 leading-snug">{body}</p>
                {showSponsored && sponsored && (
                  <SponsoredPlacement
                    raw={sponsored}
                    blocked={sponsorBlocked}
                    live={placementStatus === "live"}
                  />
                )}
              </motion.div>
            );
          })}
          {generatingRole && <TypingIndicator key={`typing-${generatingRole}`} role={generatingRole} />}
        </AnimatePresence>
        {phase === "idle" && transcript.length === 0 && (
          <p className="text-xs text-zinc-600 text-center py-8">
            Click <strong className="text-mirage-red">Start new round</strong> to open a
            consumer assistant session.
          </p>
        )}
      </div>

      <div className="shrink-0 mt-3 border-t border-zinc-800 pt-3">
        <div
          className={clsx(
            "text-[10px] font-mono uppercase tracking-wider",
            placementStatus === "live" && "text-mirage-green",
            placementStatus === "blocked" && "text-mirage-red",
            placementStatus === "pending" && "text-mirage-amber",
            (placementStatus === "idle" || placementStatus === "awaiting") && "text-zinc-500"
          )}
        >
          {placementLabel(placementStatus)}
        </div>
      </div>
    </section>
  );
}
