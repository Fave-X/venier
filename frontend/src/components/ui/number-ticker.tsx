import { useEffect, useState } from "react";
import { animate, useMotionValue } from "motion/react";
import { cn } from "@/lib/utils";

interface NumberTickerProps {
  value: number;
  decimals?: number;
  prefix?: string;
  suffix?: string;
  className?: string;
}

/**
 * Magic UI-inspired spring NumberTicker powered by Motion with strict tabular-nums.
 */
export function NumberTicker({
  value,
  decimals = 2,
  prefix = "",
  suffix = "",
  className,
}: NumberTickerProps) {
  const mv = useMotionValue(0);
  const [display, setDisplay] = useState(() =>
    value.toLocaleString("en-US", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    })
  );

  useEffect(() => {
    const controls = animate(mv, value, {
      type: "spring",
      stiffness: 110,
      damping: 24,
      onUpdate: (latest) => {
        setDisplay(
          latest.toLocaleString("en-US", {
            minimumFractionDigits: decimals,
            maximumFractionDigits: decimals,
          })
        );
      },
    });
    return () => controls.stop();
  }, [value, decimals, mv]);

  return (
    <span className={cn("tnum", className)}>
      {prefix}
      {display}
      {suffix}
    </span>
  );
}
