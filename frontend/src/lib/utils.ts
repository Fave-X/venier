import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function fmtUsd(val: number | null | undefined, decimals = 2): string {
  if (val == null || Number.isNaN(Number(val))) return "—";
  return (
    "$" +
    Number(val).toLocaleString("en-US", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    })
  );
}

export function fmtPrice(val: number | null | undefined): string {
  if (val == null || Number.isNaN(Number(val))) return "—";
  const n = Number(val);
  if (n >= 100) return "$" + n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (n >= 1) return "$" + n.toFixed(4);
  if (n >= 0.01) return "$" + n.toFixed(6);
  return "$" + n.toFixed(8);
}

export function fmtBps(val: number | null | undefined): string {
  if (val == null || Number.isNaN(Number(val))) return "—";
  const n = Number(val);
  return `${n > 0 ? "+" : ""}${n.toFixed(1)} bps`;
}

export function shortAddr(addr: string | null | undefined, head = 4, tail = 4): string {
  if (!addr) return "—";
  if (addr.length <= head + tail + 3) return addr;
  return `${addr.slice(0, head)}…${addr.slice(-tail)}`;
}

export function fmtUtc(iso: string | null | undefined): string {
  if (!iso) return "—";
  return iso.replace("T", " ").replace("Z", " UTC");
}
