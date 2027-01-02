// CodeSage mark: code brackets around a sage leaf. Same drawing as public/favicon.svg.
export default function Logo({ size = 32 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
      <defs>
        <linearGradient id="codesage-g" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#34d399" />
          <stop offset="1" stopColor="#0f766e" />
        </linearGradient>
      </defs>
      <rect width="64" height="64" rx="14" fill="url(#codesage-g)" />
      <path
        d="M21 21 L10 32 L21 43 M43 21 L54 32 L43 43"
        fill="none" stroke="#fff" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round"
      />
      <g transform="rotate(28 32 32)">
        <path d="M32 15 C40 22 40 42 32 49 C24 42 24 22 32 15 Z" fill="#fff" />
        <path d="M32 21 L32 45" stroke="#0f766e" strokeWidth="2" strokeLinecap="round" />
      </g>
    </svg>
  );
}

// Logo + wordmark, used in page headers.
export function Brand({ size = 28, subtitle }) {
  return (
    <div className="flex items-center gap-2.5">
      <Logo size={size} />
      <div className="leading-tight">
        <p className={`font-semibold tracking-tight text-zinc-100 ${size >= 40 ? "text-2xl" : ""}`}>
          Code<span className="text-emerald-400">Sage</span>
        </p>
        {subtitle && <p className="text-xs text-zinc-500">{subtitle}</p>}
      </div>
    </div>
  );
}
