"use client";

import clsx from "clsx";
import type { ArmsRaceMetric } from "@/lib/types";

type Props = {
  armsRace: ArmsRaceMetric | null;
  connected: boolean;
};

export function ArmsRaceStrip({ armsRace, connected }: Props) {
  return (
    <header className="panel shrink-0 border-b border-zinc-800 px-4 py-2.5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-white font-mono">MIRAGE</h1>
        </div>
        <div className="flex items-center gap-3 text-xs font-mono text-zinc-400">
          <span
            className={clsx(
              "inline-flex items-center gap-1.5 px-2 py-1 border",
              connected
                ? "border-mirage-green/40 text-mirage-green"
                : "border-zinc-700 text-zinc-500"
            )}
          >
            <span
              className={clsx(
                "w-1.5 h-1.5 rounded-full",
                connected ? "bg-mirage-green animate-pulse" : "bg-zinc-600"
              )}
            />
            {connected ? "LIVE" : "RECONNECTING"}
          </span>
          <span>attack v{armsRace?.attack_version ?? 1}</span>
          <span>detector v{armsRace?.detector_version ?? 1}</span>
        </div>
      </div>
    </header>
  );
}
