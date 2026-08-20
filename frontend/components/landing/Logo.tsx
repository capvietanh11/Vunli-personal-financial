interface LogoProps {
  size?: number;
  withWordmark?: boolean;
  wordmarkClassName?: string;
}

// Same brand mark as app/login/page.tsx's Logo() — kept in sync intentionally.
export function Logo({ size = 40, withWordmark = true, wordmarkClassName = "" }: LogoProps) {
  return (
    <div className="flex items-center gap-2.5">
      <div
        className="flex items-center justify-center rounded-xl bg-gradient-to-br from-[#079668] to-[#047453]"
        style={{ width: size, height: size }}
      >
        <svg width={size * 0.55} height={size * 0.55} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M12 2 3 7l9 5 9-5-9-5ZM3 12l9 5 9-5M3 17l9 5 9-5"
            stroke="#ffffff"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </div>
      {withWordmark && (
        <span className={`font-landing-heading font-bold ${wordmarkClassName}`}>FinMate</span>
      )}
    </div>
  );
}
