import { useEffect, useRef, useState } from "react";
import { Check, Copy, ShieldCheck, X } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ReceiptRecord } from "@/types/autopsy";

interface ReceiptDrawerProps {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle: string;
  receipts: ReceiptRecord[];
  light?: boolean;
}

export function ReceiptDrawer({
  open,
  onClose,
  title,
  subtitle,
  receipts,
  light = false,
}: ReceiptDrawerProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [sourceFilter, setSourceFilter] = useState<string>("all");
  const [copiedId, setCopiedId] = useState<string | null>(null);

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (open && !dlg.open) {
      dlg.showModal();
    } else if (!open && dlg.open) {
      dlg.close();
    }
  }, [open]);

  // Light-dismiss pointer-position fallback when closedby="any" is unsupported (Modern Web Guidance)
  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg || "closedBy" in HTMLDialogElement.prototype) return;
    let pressedOutside = false;
    const isOutside = (e: PointerEvent) => {
      const r = dlg.getBoundingClientRect();
      return (
        e.clientX < r.left ||
        e.clientX > r.right ||
        e.clientY < r.top ||
        e.clientY > r.bottom
      );
    };
    const onDown = (e: PointerEvent) => {
      pressedOutside = isOutside(e);
    };
    const onUp = (e: PointerEvent) => {
      if (pressedOutside && isOutside(e)) dlg.close();
    };
    dlg.addEventListener("pointerdown", onDown);
    dlg.addEventListener("pointerup", onUp);
    return () => {
      dlg.removeEventListener("pointerdown", onDown);
      dlg.removeEventListener("pointerup", onUp);
    };
  }, []);

  const filtered = receipts.filter(
    (r) => sourceFilter === "all" || r.source === sourceFilter
  );

  const handleCopy = (id: string, text: string) => {
    navigator.clipboard?.writeText(text).then(() => {
      setCopiedId(id);
      setTimeout(() => setCopiedId((prev) => (prev === id ? null : prev)), 1500);
    });
  };

  const sources = ["all", ...Array.from(new Set(receipts.map((r) => r.source)))];

  return (
    <dialog
      ref={dialogRef}
      {...({ closedby: "any" } as Record<string, string>)}
      onClose={onClose}
      aria-labelledby="ea-receipt-dialog-title"
      className={cn(
        "m-auto w-[min(820px,95vw)] max-h-[86vh] rounded-2xl border p-0 shadow-2xl backdrop:bg-black/70",
        light
          ? "border-[#e2e8f0] bg-[#ffffff] text-[#0f172a]"
          : "border-[#232836] bg-[#0f1115] text-[#f3f4f6]"
      )}
    >
      <div
        className={cn(
          "sticky top-0 z-10 flex items-start justify-between gap-4 border-b px-6 py-4",
          light ? "border-[#e2e8f0] bg-[#ffffff]" : "border-[#232836] bg-[#0f1115]"
        )}
      >
        <div>
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-[var(--ea-accent,#10b981)]" aria-hidden="true" />
            <h1 id="ea-receipt-dialog-title" className="text-base font-semibold tracking-tight">
              {title}
            </h1>
          </div>
          <p className={cn("mt-0.5 text-xs", light ? "text-[#475569]" : "text-[#9ca3af]")}>
            {subtitle} · <strong>Data by CoinGecko API</strong>
          </p>
          <div className="mt-3 flex flex-wrap gap-1.5">
            {sources.map((src) => (
              <button
                key={src}
                type="button"
                onClick={() => setSourceFilter(src)}
                className={cn(
                  "rounded-full border px-2.5 py-0.5 text-xs font-medium font-mono-tech cursor-pointer",
                  sourceFilter === src
                    ? "border-[var(--ea-accent,#10b981)] bg-[var(--ea-accent-soft,rgba(16,185,129,0.14))] text-[var(--ea-accent,#10b981)]"
                    : light
                    ? "border-[#e2ddd3] text-[#5c616c]"
                    : "border-[#262c3a] text-[#939bb0]"
                )}
              >
                {src}
              </button>
            ))}
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          autoFocus
          aria-label="Close receipt drawer"
          className={cn(
            "inline-flex h-8 w-8 items-center justify-center rounded-full border cursor-pointer",
            light
              ? "border-[#e2ddd3] hover:bg-[#f5f3ee]"
              : "border-[#262c3a] hover:bg-white/5"
          )}
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="grid gap-3 p-6">
        {filtered.slice(0, 40).map((r) => (
          <article
            key={r.receipt_id}
            className={cn(
              "grid gap-2 rounded-xl border p-3.5",
              light
                ? "border-[#e2e8f0] bg-[#f8fafc]"
                : "border-[#232836] bg-[#151820]"
            )}
          >
            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono-tech">
              <span className="font-semibold">
                {r.source} · {r.receipt_id}
              </span>
              <span
                className={cn(
                  "rounded-[4px] border px-2 py-0.5 tnum",
                  r.status_code === 200
                    ? light
                      ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                      : "border-emerald-500/35 bg-emerald-500/10 text-emerald-400"
                    : "border-amber-500/40 text-amber-400"
                )}
              >
                HTTP {r.status_code} · {r.elapsed_ms}ms
              </span>
            </div>
            <div className={cn("break-all text-xs font-mono-tech", light ? "text-[#4b505b]" : "text-[#9da6bb]")}>
              {r.endpoint}
            </div>
            <div className={cn("break-all text-[11px] font-mono-tech", light ? "text-[#6c717d]" : "text-[#7a8499]")}>
              SHA-256: {r.sha256}
            </div>
            <div
              className={cn(
                "flex items-center gap-2 rounded-lg border px-2.5 py-2",
                light ? "border-[#e5e1d8] bg-white" : "border-[#222836] bg-[#0a0c10]"
              )}
            >
              <code className="flex-1 overflow-x-auto whitespace-nowrap text-[11px] font-mono-tech">
                {r.curl}
              </code>
              <button
                type="button"
                onClick={() => handleCopy(r.receipt_id, r.curl)}
                className="inline-flex shrink-0 items-center gap-1 rounded-full bg-[var(--ea-accent,#10b981)] px-3 py-1 text-[11px] font-semibold text-[var(--ea-accent-fg,#052e20)] cursor-pointer"
              >
                {copiedId === r.receipt_id ? (
                  <>
                    <Check className="h-3 w-3" /> Copied
                  </>
                ) : (
                  <>
                    <Copy className="h-3 w-3" /> Copy curl
                  </>
                )}
              </button>
            </div>
          </article>
        ))}
      </div>
    </dialog>
  );
}
