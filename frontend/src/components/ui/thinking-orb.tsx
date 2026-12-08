import { useEffect, useRef } from "react";
import { cn } from "@/lib/utils";

export type ThinkingOrbState = "searching" | "solving" | "working";

interface ThinkingOrbProps {
  size?: number;
  state?: ThinkingOrbState;
  className?: string;
}

const PALETTE = ["#2E2B59", "#8DB9F0", "#F5B69E"] as const;

interface OrbDot {
  ring: number;
  baseAngle: number;
  radiusRatio: number;
  dotSize: number;
  color: string;
  phase: number;
}

const DOTS: OrbDot[] = [
  // Core ring (4 dots)
  ...Array.from({ length: 4 }, (_, i) => ({
    ring: 0,
    baseAngle: (i * Math.PI) / 2,
    radiusRatio: 0.16,
    dotSize: 2.2,
    color: PALETTE[i % 2 === 0 ? 0 : 2],
    phase: i * 0.8,
  })),
  // Inner orbital ring (6 dots)
  ...Array.from({ length: 6 }, (_, i) => ({
    ring: 1,
    baseAngle: (i * Math.PI) / 3,
    radiusRatio: 0.31,
    dotSize: 1.9,
    color: PALETTE[i % 3],
    phase: i * 0.55,
  })),
  // Outer constellation ring (8 dots)
  ...Array.from({ length: 8 }, (_, i) => ({
    ring: 2,
    baseAngle: (i * Math.PI) / 4,
    radiusRatio: 0.44,
    dotSize: 1.6,
    color: PALETTE[(i + 1) % 3],
    phase: i * 0.42,
  })),
];

/**
 * Animated 2D canvas dotted orb inspired by Jakubantalik/thinking-orbs,
 * tuned to Venier's twilight-indigo, powder-blue, and warm-peach palette.
 */
export function ThinkingOrb({
  size = 32,
  state = "searching",
  className,
}: ThinkingOrbProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const dpr = typeof window !== "undefined" ? Math.min(window.devicePixelRatio || 1, 2) : 1;
    canvas.width = Math.round(size * dpr);
    canvas.height = Math.round(size * dpr);
    canvas.style.width = `${size}px`;
    canvas.style.height = `${size}px`;

    const reduceMotion =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

    let rafId = 0;
    const startMs = performance.now();

    const drawFrame = (elapsedSec: number) => {
      ctx.save();
      ctx.scale(dpr, dpr);
      ctx.clearRect(0, 0, size, size);

      const cx = size / 2;
      const cy = size / 2;
      const speedMult = state === "searching" ? 1.35 : state === "solving" ? 0.95 : 1.15;

      for (const dot of DOTS) {
        const dir = dot.ring % 2 === 0 ? 1 : -1;
        const speed = (0.9 + dot.ring * 0.35) * speedMult * dir;
        const angle = dot.baseAngle + elapsedSec * speed;

        const breath =
          state === "solving"
            ? 1 + 0.14 * Math.sin(elapsedSec * 2.4 + dot.phase)
            : 1 + 0.08 * Math.sin(elapsedSec * 3.1 + dot.phase);

        const r = size * dot.radiusRatio * breath;
        const x = cx + Math.cos(angle) * r;
        const y = cy + Math.sin(angle) * r;
        const alpha = 0.55 + 0.45 * (0.5 + 0.5 * Math.sin(elapsedSec * 2.8 + dot.phase));

        ctx.globalAlpha = reduceMotion ? 0.9 : alpha;
        ctx.fillStyle = dot.color;
        ctx.beginPath();
        ctx.arc(x, y, (dot.dotSize * size) / 32, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    };

    if (reduceMotion) {
      drawFrame(0.35);
      return;
    }

    const tick = (now: number) => {
      drawFrame((now - startMs) / 1000);
      rafId = requestAnimationFrame(tick);
    };
    rafId = requestAnimationFrame(tick);

    return () => {
      if (rafId) cancelAnimationFrame(rafId);
    };
  }, [size, state]);

  return (
    <canvas
      ref={canvasRef}
      width={size}
      height={size}
      aria-hidden="true"
      className={cn("shrink-0 block", className)}
    />
  );
}
