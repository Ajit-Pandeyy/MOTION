import { ArrowLeft, Moon, Sun } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "../components/ui/Badge";
import { useTheme } from "../context/ThemeContext";
import "../styles/typography-preview.css";

interface FontCandidate {
  name: string;
  cssFamily: string;
  license: string;
  weights: number[];
  sizeSummary: string;
  characterNote: string;
}

const CANDIDATES: FontCandidate[] = [
  {
    name: "Syncopate",
    cssFamily: '"Preview-Syncopate", sans-serif',
    license: "Apache-2.0",
    weights: [400, 700],
    sizeSummary: "20.4 KB (400 + 700 woff2)",
    characterNote: "Wide, architectural uppercase proportions suited for wordmarks.",
  },
  {
    name: "Michroma",
    cssFamily: '"Preview-Michroma", sans-serif',
    license: "SIL OFL 1.1",
    weights: [400],
    sizeSummary: "11.3 KB (400 woff2)",
    characterNote: "Sleek, extended micro-geometric sans (Regular 400 only).",
  },
  {
    name: "Audiowide",
    cssFamily: '"Preview-Audiowide", sans-serif',
    license: "SIL OFL 1.1",
    weights: [400],
    sizeSummary: "13.4 KB (400 woff2)",
    characterNote: "Soft-cornered techno-geometric display face (Regular 400 only).",
  },
  {
    name: "Chakra Petch",
    cssFamily: '"Preview-ChakraPetch", sans-serif',
    license: "SIL OFL 1.1",
    weights: [400, 700],
    sizeSummary: "19.1 KB (400 + 700 woff2)",
    characterNote: "Crisp chamfered square-sans; high legibility at both display & subhead sizes.",
  },
  {
    name: "Oxanium",
    cssFamily: '"Preview-Oxanium", sans-serif',
    license: "SIL OFL 1.1",
    weights: [400, 700],
    sizeSummary: "24.1 KB (400 + 700 woff2)",
    characterNote: "Clean, balanced modern geometric display sans with full 400 & 700 weights.",
  },
];

export function TypographyPreviewPage() {
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen bg-[var(--color-bg-canvas)] text-[var(--color-text-primary)]">
      <header className="sticky top-0 z-20 border-b border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-6 py-3.5">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-2.5 py-1.5 text-xs font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>Dashboard</span>
            </Link>
            <div>
              <h1 className="text-sm font-semibold">
                Typography Exploration · Display Font Candidates
              </h1>
              <p className="text-[11px] text-[var(--color-text-muted)]">
                Temporary /typography-preview route · Self-hosted woff2 · Body remains Inter/system
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={toggleTheme}
            aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
            className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-3 py-1.5 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-bg-subtle)]"
          >
            {theme === "dark" ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
            <span>{theme === "dark" ? "Light Mode" : "Dark Mode"}</span>
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-5xl space-y-6 px-6 py-8">
        {CANDIDATES.map((font) => (
          <section
            key={font.name}
            className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-6"
          >
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--color-border-subtle)] pb-4">
              <div>
                <h2 className="text-base font-semibold text-[var(--color-text-primary)]">
                  {font.name}
                </h2>
                <p className="mt-0.5 text-xs text-[var(--color-text-secondary)]">
                  {font.characterNote}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone="pastel">{font.license}</Badge>
                <Badge tone="neutral">Weights: {font.weights.join(", ")}</Badge>
                <Badge tone="neutral">{font.sizeSummary}</Badge>
              </div>
            </div>

            <div className="mt-5 grid grid-cols-1 gap-6 md:grid-cols-2">
              {font.weights.map((weight) => (
                <div
                  key={weight}
                  className="rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] p-5 space-y-3"
                >
                  <p className="micro-label">
                    Weight {weight} ({weight === 700 ? "Bold" : "Regular"})
                  </p>
                  <p
                    style={{ fontFamily: font.cssFamily, fontWeight: weight }}
                    className="text-3xl tracking-[0.12em] text-[var(--color-text-primary)]"
                  >
                    MOTION
                  </p>
                  <p
                    style={{ fontFamily: font.cssFamily, fontWeight: weight }}
                    className="text-sm tracking-wide text-[var(--color-text-secondary)]"
                  >
                    Stay in the motion.
                  </p>
                  <p
                    style={{ fontFamily: font.cssFamily, fontWeight: weight }}
                    className="text-xl leading-snug text-[var(--color-text-primary)]"
                  >
                    Good afternoon, Ajit.
                  </p>
                  <p
                    style={{ fontFamily: font.cssFamily, fontWeight: weight }}
                    className="text-sm leading-relaxed text-[var(--color-text-secondary)]"
                  >
                    Your campus. Your opportunities. Your next move.
                  </p>
                </div>
              ))}
            </div>
          </section>
        ))}
      </main>
    </div>
  );
}
