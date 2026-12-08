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
