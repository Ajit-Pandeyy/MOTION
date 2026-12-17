import { useTheme } from "../../context/ThemeContext";

interface ThemeToggleProps {
  className?: string;
}

export function ThemeToggle({ className = "" }: ThemeToggleProps) {
  const { theme, toggleTheme } = useTheme();
  const isDark = theme === "dark";

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-pressed={isDark}
      aria-label={isDark ? "Switch to light theme" : "Switch to dark theme"}
      title={isDark ? "Switch to light mode" : "Switch to dark mode"}
      className={`group relative inline-flex h-[30px] w-[66px] shrink-0 cursor-pointer select-none items-center rounded-full p-[3px] transition-colors sm:h-[34px] sm:w-[80px] ${
        isDark
          ? "border border-white/15 bg-[#2A2A2E] shadow-[inset_0_2px_5px_rgba(0,0,0,0.65),0_1px_0_rgba(255,255,255,0.06)]"
          : "border border-black/15 bg-[#D4D6DA] shadow-[inset_0_2px_4px_rgba(0,0,0,0.22),0_1px_0_rgba(255,255,255,0.85)]"
      } ${className}`}
      style={{
        transitionDuration: "var(--motion-duration-theme)",
        transitionTimingFunction: "var(--motion-ease-standard)",
      }}
    >
      {/* Inner recessed track */}
      <span
        className={`relative flex h-full w-full items-center overflow-hidden rounded-full ${
          isDark
            ? "bg-[#1A1A1D] shadow-[inset_0_2px_6px_rgba(0,0,0,0.8)]"
            : "bg-[#E4E6EA] shadow-[inset_0_2px_5px_rgba(0,0,0,0.16)]"
        }`}
      >
        {/* Letter-spaced LIGHT / DARK micro-labels */}
        <span
          aria-hidden="true"
          className={`pointer-events-none absolute left-2 text-[7px] font-semibold tracking-[0.14em] transition-opacity duration-200 sm:left-2.5 sm:text-[8px] ${
            isDark ? "text-zinc-200 opacity-90" : "text-zinc-900 opacity-0"
          }`}
        >
          DARK
        </span>
        <span
          aria-hidden="true"
          className={`pointer-events-none absolute right-1.5 text-[7px] font-semibold tracking-[0.14em] transition-opacity duration-200 sm:right-2 sm:text-[8px] ${
            isDark ? "text-zinc-200 opacity-0" : "text-zinc-700 opacity-90"
          }`}
        >
          LIGHT
        </span>

        {/* Dimensional black spherical thumb */}
        <span
          aria-hidden="true"
          className={`relative z-10 block h-[22px] w-[22px] rounded-full transition-transform group-active:scale-[0.92] sm:h-[26px] sm:w-[26px] ${
            isDark ? "translate-x-[36px] sm:translate-x-[46px]" : "translate-x-[2px]"
          }`}
          style={{
            transitionDuration: "var(--motion-duration-theme)",
            transitionTimingFunction: "var(--motion-ease-spring)",
            background:
              "radial-gradient(circle at 34% 30%, #4A4A4F 0%, #1C1C1F 46%, #070708 100%)",
            boxShadow: isDark
              ? "0 2px 6px rgba(0,0,0,0.75), inset 0 1px 1px rgba(255,255,255,0.22)"
              : "0 2px 6px rgba(0,0,0,0.35), inset 0 1px 1px rgba(255,255,255,0.25)",
          }}
        />
      </span>
    </button>
  );
}
