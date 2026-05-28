"use client";

import { ArmsRaceStrip } from "@/components/arms-race/ArmsRaceStrip";
import { AttackPanel } from "@/components/red-team/AttackPanel";
import { FirewallPanel } from "@/components/firewall/FirewallPanel";
import { useMirageSocket } from "@/hooks/useMirageSocket";

export default function Dashboard() {
  const {
    connected,
    messages,
    fraudScore,
    armsRace,
    policyUpdate,
    roundStatus,
    activeRound,
    placementStatus,
    analyzingTranscript,
    stepping,
    generatingRole,
    startRound,
    stepRound,
  } = useMirageSocket();

  return (
    <main className="h-dvh w-full overflow-hidden flex flex-col">
      <ArmsRaceStrip armsRace={armsRace} connected={connected} />

      <div className="flex-1 min-h-0 grid grid-cols-2 divide-x divide-zinc-800 border-t border-zinc-800">
        <AttackPanel
          messages={messages}
          roundStatus={roundStatus}
          activeRound={activeRound}
          placementStatus={placementStatus}
          stepping={stepping}
          generatingRole={generatingRole}
          onStartRound={startRound}
          onStepRound={stepRound}
        />
        <FirewallPanel
          fraudScore={fraudScore}
          policyUpdate={policyUpdate}
          analyzingTranscript={analyzingTranscript}
        />
      </div>
    </main>
  );
}
