interface EarthIconProps {
  className?: string;
  label?: string;
}

/** Crisp inline SVG Earth icon (consistent across Windows, iOS, Android, and PNG exports). */
export function EarthIcon({ className = 'w-4 h-4 shrink-0', label = 'World' }: EarthIconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      className={`inline-block ${className}`}
      role="img"
      aria-label={label}
    >
      <defs>
        <radialGradient id="demochessy-earth-ocean" cx="35%" cy="32%" r="70%">
          <stop offset="0%" stopColor="#60A5FA" />
          <stop offset="60%" stopColor="#2563EB" />
          <stop offset="100%" stopColor="#1E3A8A" />
        </radialGradient>
        <clipPath id="demochessy-earth-clip">
          <circle cx="12" cy="12" r="10" />
        </clipPath>
      </defs>

      <circle cx="12" cy="12" r="10" fill="url(#demochessy-earth-ocean)" />

      <g clipPath="url(#demochessy-earth-clip)" fill="#4ADE80">
        {/* Americas */}
        <path d="M2.5 7.2c1.4-.8 3.2-1.2 4.5-.2.9.7.5 1.8 1.2 2.4.7.6 1.7.8 1.4 1.9-.3 1.1-1.3 1.3-1.4 2.4-.1.9.7 1.4.4 2.6-.3 1.1-.8 2.2-1.3 3.2-1 .1-1.8-.3-2.3-1.1-.4-.8-.1-1.9-.6-2.7-.5-.8-1.4-1.2-1.7-2.2-.3-1 .3-2-.2-3-.5-.8-.8-2.3 0-3.3z" />
        {/* Europe & Africa */}
        <path d="M12.2 5.4c1.3-.6 3-.3 4 .5.8.6 1.5 1.5 1 2.4-.5.8-1.6.7-2.1 1.4-.5.6.3 1.3 1 1.6 1 .4 2.1 1.1 2 2.4-.1 1.3-.8 2.4-1.3 3.6-.5 1.1-1.1 2.2-2.2 2.1-.9-.1-1.1-1.3-1.3-2.2-.2-1-.6-1.9-1.1-2.8-.6-1-.9-2.2-.3-3.2.5-.8 1.4-1 1.6-1.8.2-.7-.7-1.1-.9-1.9-.2-.8-.3-1.6.4-2.1z" />
        {/* Asia / Oceania hint */}
        <path d="M17.2 5.2c1.7.1 3.6 1.1 4.4 2.7.5 1 .4 2.3-.5 2.9-.8.5-1.9.1-2.7.5-.7.4-.9 1.3-1.7 1.4-.8.1-1.2-.8-1.2-1.6 0-.9.6-1.6.5-2.5-.1-.9-.6-1.8-.2-2.6.2-.5.8-.8 1.4-.8z" />
        <path d="M18.6 15.8c.9-.2 2.1.3 2.4 1.2.3.8-.3 1.7-1.1 2-.8.3-1.9.1-2.1-.8-.2-.8.1-2.2.8-2.4z" />
      </g>

      {/* Subtle glass highlight & crisp rim */}
      <circle cx="12" cy="12" r="10" fill="none" stroke="rgba(255,255,255,0.28)" strokeWidth="0.8" />
    </svg>
  );
}
