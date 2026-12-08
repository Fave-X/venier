import { cn } from "@/lib/utils";

interface BorderBeamProps {
  color?: string;
  className?: string;
}

/**
 * Restrained directional edge highlight (avoids radial-halo tells on dark surfaces).
 */
export function BorderBeam({ color = "#10b981", className }: BorderBeamProps) {
  return (
    <div
      aria-hidden="true"
      className={cn("pointer-events-none absolute inset-x-0 top-0 h-[1.5px] opacity-80", className)}
      style={{
        background: `linear-gradient(90deg, transparent 0%, ${color} 50%, transparent 100%)`,
      }}
    />
  );
}
