interface MotionMarkProps {
  className?: string;
}

/**
 * Standalone angular geometric M symbol with balanced 10-unit legs and crisp chevron cut.
 * Uses currentColor so it adapts seamlessly across light and dark themes.
 */
export function MotionMark({ className = "h-6 w-[27px]" }: MotionMarkProps) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 64 56"
      fill="none"
      shapeRendering="geometricPrecision"
      aria-hidden="true"
      className={className}
    >
      <path d="M6 4L32 30L58 4V14L32 40L6 14V4Z" fill="currentColor" />
      <path d="M6 21L32 47L58 21V52H48V35L32 51L16 35V52H6V21Z" fill="currentColor" />
    </svg>
  );
}

interface MotionWordmarkProps {
  className?: string;
}

/**
 * Custom forward-slanted (11 deg) geometric MOTION wordmark with selective diagonal cuts.
 */
export function MotionWordmark({ className = "h-4 w-auto" }: MotionWordmarkProps) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 282 52"
      fill="none"
      shapeRendering="geometricPrecision"
      role="img"
      aria-label="MOTION"
      className={className}
    >
      <g transform="translate(8, 0) skewX(-11)">
        <path d="M2 46L7 6H18L27 29L39 6H50L45 46H35L38 22L28 41H21L14 22L11 46H2Z" fill="currentColor" />
        <path
          fillRule="evenodd"
          clipRule="evenodd"
          d="M62 12C63 8 66 6 71 6H92C97 6 99 9 99 13L96 40C95 44 92 46 87 46H66C61 46 59 43 59 39L62 12ZM71 15L68 37H87L90 15H71Z"
          fill="currentColor"
        />
        <path d="M108 6H150L144 15H131L127 46H117L121 15H104L108 6Z" fill="currentColor" />
        <path d="M156 6H167L162 46H151L156 6Z" fill="currentColor" />
        <path
          fillRule="evenodd"
          clipRule="evenodd"
          d="M179 12C180 8 183 6 188 6H209C214 6 216 9 216 13L213 40C212 44 209 46 204 46H183C178 46 176 43 176 39L179 12ZM188 15L185 37H204L207 15H188Z"
          fill="currentColor"
        />
        <path d="M225 46L230 6H241L254 31L257 6H267L262 46H251L238 21L235 46H225Z" fill="currentColor" />
      </g>
    </svg>
  );
}

interface MotionLogoProps {
  showTagline?: boolean;
  compact?: boolean;
  markClassName?: string;
  wordmarkClassName?: string;
}

export function MotionLogo({
  showTagline = false,
  compact = false,
  markClassName = "h-6 w-[27px]",
  wordmarkClassName = "h-4 w-auto",
}: MotionLogoProps) {
  return (
    <span className="inline-flex items-center gap-2.5 text-[var(--color-text-primary)]">
      <MotionMark className={`shrink-0 ${markClassName}`} />
      {!compact ? (
        <span className="flex flex-col leading-none">
          <MotionWordmark className={wordmarkClassName} />
          {showTagline ? (
            <span className="mt-1 text-[10px] font-normal text-[var(--color-text-muted)]">
              Stay in the motion.
            </span>
          ) : null}
        </span>
      ) : null}
    </span>
  );
}
