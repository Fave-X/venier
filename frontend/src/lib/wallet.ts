const BASE58_PUBKEY_RE = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;

interface SolanaProvider {
  isPhantom?: boolean;
  isSolflare?: boolean;
  connect: (opts?: { onlyIfTrusted?: boolean }) => Promise<{ publicKey?: { toString(): string } }>;
}

declare global {
  interface Window {
    solana?: SolanaProvider;
    solflare?: SolanaProvider;
  }
}

export function isValidSolanaPubkey(addr: string): boolean {
  return BASE58_PUBKEY_RE.test(addr.trim());
}

export async function connectBrowserWallet(
  preferred: "phantom" | "solflare" = "phantom"
): Promise<{ provider: string; publicKey: string }> {
  const providerObj =
    preferred === "solflare"
      ? window.solflare ?? window.solana
      : window.solana ?? window.solflare;

  if (!providerObj) {
    throw new Error(
      "No Phantom or Solflare extension detected. Paste any Solana pubkey or use a /judge preset."
    );
  }

  const resp = await providerObj.connect({ onlyIfTrusted: false });
  const pk = resp?.publicKey?.toString();
  if (!pk || !isValidSolanaPubkey(pk)) {
    throw new Error("Wallet connected but no valid Solana public key was returned.");
  }

  const label = providerObj.isSolflare ? "Solflare" : "Phantom";
  return { provider: label, publicKey: pk };
}
