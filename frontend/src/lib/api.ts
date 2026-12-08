import type { JudgeSummary, PopulationStudy, WalletSnapshot } from "@/types/autopsy";

async function fetchJsonWithFallback<T>(primary: string, fallback?: string): Promise<T> {
  try {
    const res = await fetch(primary, { headers: { Accept: "application/json" } });
    if (res.ok) {
      return (await res.json()) as T;
    }
  } catch {
    // Fall back to committed static snapshot JSON
  }
  if (!fallback) {
    throw new Error(`Request failed: ${primary}`);
  }
  const fb = await fetch(fallback, { headers: { Accept: "application/json" } });
  if (!fb.ok) {
    throw new Error(`Snapshot unavailable (${fb.status})`);
  }
  return (await fb.json()) as T;
}

export async function fetchJudgeSummary(): Promise<JudgeSummary> {
  return fetchJsonWithFallback<JudgeSummary>("/api/snapshots", "/snapshots/judge_summary.json");
}

export async function fetchPopulationStudy(): Promise<PopulationStudy | null> {
  try {
    const res = await fetch("/snapshots/population_study.json", {
      headers: { Accept: "application/json" },
    });
    if (!res.ok) return null;
    return (await res.json()) as PopulationStudy;
  } catch {
    return null;
  }
}

export async function fetchCuratedSnapshot(slug: string): Promise<WalletSnapshot> {
  return fetchJsonWithFallback<WalletSnapshot>(
    `/api/snapshots/${encodeURIComponent(slug)}`,
    `/snapshots/${encodeURIComponent(slug)}.json`
  );
}

export async function fetchLiveWalletAudit(
  wallet: string,
  maxSwaps = 15,
  rpcLimit = 4
): Promise<WalletSnapshot> {
  const params = new URLSearchParams({
    wallet: wallet.trim(),
    max_swaps: String(maxSwaps),
    rpc_limit: String(rpcLimit),
  });
  const res = await fetch(`/api/audit?${params.toString()}`, {
    headers: { Accept: "application/json" },
  });
  const body = (await res.json()) as WalletSnapshot & { error?: string };
  if (!res.ok) {
    throw new Error(body.error || `Audit failed with HTTP ${res.status}`);
  }
  return body;
}
