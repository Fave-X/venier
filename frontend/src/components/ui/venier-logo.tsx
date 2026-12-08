import { motion } from "motion/react";

interface VenierLogoProps {
  className?: string;
}

/**
 * Venier geometric V caliper mark (#2E2B59 squircle, #8DB9F0 oracle arm, #FFFFFF fill arm, #F5B69E tip).
 */
export function VenierLogo({ className = "h-7 w-7" }: VenierLogoProps) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 32 32"
      fill="none"
      className={className}
      aria-hidden="true"
    >
      <rect width="32" height="32" rx="9" fill="#2E2B59" />
      <path
        d="M8.5 9.5L15.6 22.8"
        stroke="#8DB9F0"
        strokeWidth="2.8"
        strokeLinecap="round"
      />
      <path
        d="M23.5 9.5L16.4 22.8"
        stroke="#FFFFFF"
        strokeWidth="2.8"
        strokeLinecap="round"
      />
      <circle cx="16" cy="22.8" r="2.3" fill="#F5B69E" />
    </svg>
  );
}

/**
 * Studio-grade animated Venier logo lockup for the homepage hero reveal.
 */
export function VenierLogoReveal() {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
      className="inline-flex items-center gap-3.5"
    >
      <motion.svg
        xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 32 32"
        fill="none"
        className="h-14 w-14 shrink-0 shadow-[0_14px_28px_-10px_rgba(46,43,89,0.45)] rounded-[16px]"
        aria-hidden="true"
        initial={{ scale: 0.88, rotate: -4 }}
        animate={{ scale: 1, rotate: 0 }}
        transition={{ type: "spring", stiffness: 260, damping: 20 }}
      >
        <rect width="32" height="32" rx="9" fill="#2E2B59" />
        <motion.path
          d="M8.5 9.5L15.6 22.8"
          stroke="#8DB9F0"
          strokeWidth="2.8"
          strokeLinecap="round"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={{ duration: 0.55, delay: 0.12, ease: [0.22, 1, 0.36, 1] }}
        />
        <motion.path
          d="M23.5 9.5L16.4 22.8"
          stroke="#FFFFFF"
          strokeWidth="2.8"
          strokeLinecap="round"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={{ duration: 0.55, delay: 0.24, ease: [0.22, 1, 0.36, 1] }}
        />
        <motion.circle
          cx="16"
          cy="22.8"
          r="2.3"
          fill="#F5B69E"
          initial={{ scale: 0, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ type: "spring", stiffness: 360, damping: 18, delay: 0.45 }}
        />
      </motion.svg>

      <motion.span
        initial={{ opacity: 0, x: -8 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.45, delay: 0.2, ease: [0.22, 1, 0.36, 1] }}
        className="font-display-grotesk text-2xl font-bold tracking-tight text-[#1E1B3A]"
      >
        Venier
      </motion.span>
    </motion.div>
  );
}
