import { useState } from "react";
import { Check, Copy, Scissors, Terminal } from "lucide-react";
import { BorderBeam } from "@/components/ui/border-beam";
import { cn, fmtBps, fmtUsd } from "@/lib/utils";
import type { RetentionCard } from "@/types/autopsy";

interface RetentionDirectiveProps {
  card: RetentionCard;
  verifierCommand?: string | null;
  accentColor?: string;
  light?: boolean;
  showBeam?: boolean;
  flat?: boolean;
}

export function RetentionDirective({
  card,
  verifierCommand,
  accentColor = "#4f46e5",
  light = false,
  showBeam = true,
  flat = false,
}: RetentionDirectiveProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    if (!verifierCommand) return;
    navigator.clipboard?.writeText(verifierCommand).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  };

  const jup = card.jupiter_split_simulation;

  return (
    <div
      className={cn(
        "relative",
        !flat &&
          cn(
            "overflow-hidden rounded-xl border p-5",
            light
              ? "border-[var(--ea-highlight-border,#e2e8f0)] bg-[var(--ea-highlight-bg,#f8fafc)]"
              : "border-[#232836] bg-[#151820]"
          )
      )}
    >
      {showBeam && <BorderBeam color={accentColor} />}

      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div className="flex items-center gap-2">
          <Scissors className="h-4 w-4 text-[var(--ea-accent)]" aria-hidden="true" />
          <h3 className="text-[17px] font-semibold tracking-tight">{card.title}</h3>
        </div>
        {jup ? (
          <span className="font-mono-tech text-xs font-medium text-[var(--ea-accent)] tnum">
            Jupiter 4-clip quote ({jup.target_symbol || "worst leak"}):{" "}
            {fmtBps(-jup.estimated_bps_saved)} ({fmtUsd(jup.estimated_usd_saved)} saved)
          </span>
        ) : (
          <span className={cn("font-mono-tech text-xs tnum", light ? "text-[#475569]" : "text-[#9ca3af]")}>
            Recommended max single clip: {fmtUsd(card.recommended_max_clip_usd)}
          </span>
        )}
      </div>

      <ol className="mt-3 grid gap-2 pl-5 text-[13px] leading-relaxed list-decimal text-pretty">
        {card.lines.map((line, i) => (
          <li key={i} className="text-pretty">{line.replace(/^\d+\.\s*/, "")}</li>
        ))}
      </ol>

      {verifierCommand && (
        <div
          className={cn(
            "mt-4 flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-2",
            light ? "border-[#e2e8f0] bg-white" : "border-[#232836] bg-[#0f1115]"
          )}
        >
          <div className="flex items-center gap-2 overflow-x-auto">
            <Terminal className="h-3.5 w-3.5 shrink-0 text-[var(--ea-accent)]" aria-hidden="true" />
            <code className="font-mono-tech text-xs whitespace-nowrap">{verifierCommand}</code>
          </div>
          <button
            type="button"
            onClick={handleCopy}
            className={cn(
              "inline-flex items-center gap-1 rounded-full border px-3 py-1 text-xs font-medium cursor-pointer transition-colors",
              light
                ? "border-[#e2e8f0] bg-[#f8fafc] text-[#0f172a] hover:border-[#94a3b8]"
                : "border-[#2b3140] bg-[#1a1e29] text-[#f3f4f6] hover:border-[#4b5563]"
            )}
          >
            {copied ? (
              <>
                <Check className="h-3 w-3 text-[var(--ea-accent)]" /> Copied
              </>
            ) : (
              <>
                <Copy className="h-3 w-3" /> Copy Proof CLI
              </>
            )}
          </button>
        </div>
      )}
    </div>
  );
}
