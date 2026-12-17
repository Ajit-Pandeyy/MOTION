import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { updatePreferences } from "../api/user";
import type { DashboardShellContext } from "../components/layout/DashboardShell";
import { Card } from "../components/ui/Card";
import { StateBlock } from "../components/ui/StateBlock";
import { CATEGORY_META, type AnnouncementCategorySlug } from "../types/announcement";

interface InterestsPageProps {
  ctx: DashboardShellContext;
}

export function InterestsPage({ ctx }: InterestsPageProps) {
  const [categories, setCategories] = useState<AnnouncementCategorySlug[]>([]);
  const [opportunityText, setOpportunityText] = useState("");
  const [techText, setTechText] = useState("");
  const [careerText, setCareerText] = useState("");
  const [learningText, setLearningText] = useState("");

  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (!ctx.preferences) return;
    setCategories(ctx.preferences.preferred_categories || []);
    setOpportunityText((ctx.preferences.opportunity_interests || []).join(", "));
    setTechText((ctx.preferences.technology_interests || []).join(", "));
    setCareerText((ctx.preferences.career_domains || []).join(", "));
    setLearningText((ctx.preferences.learning_interests || []).join(", "));
  }, [ctx.preferences]);

  if (ctx.userLoading) {
    return (
      <StateBlock
        eyebrow="Loading"
        title="Loading preferences"
        description="Fetching your saved interests from the MOTION backend."
      />
    );
  }

  if (!ctx.isAuthenticated) {
    return (
      <div className="mx-auto max-w-3xl space-y-4">
        <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">My Interests</h1>
        <StateBlock
          eyebrow="Authentication Required"
          title="Sign in to save your preferences"
          description="Preferred categories and interests are persisted per authenticated student account."
          action={
            <Link
              to="/settings"
              className="inline-flex rounded-[var(--radius-md)] bg-[var(--color-accent)] px-3.5 py-2 text-xs font-medium text-white hover:bg-[var(--color-accent-hover)]"
            >
              Go to Settings
            </Link>
          }
        />
      </div>
    );
  }

  const toggleCategory = (slug: AnnouncementCategorySlug) => {
    setCategories((prev) =>
      prev.includes(slug) ? prev.filter((c) => c !== slug) : [...prev, slug]
    );
  };

  const splitList = (raw: string) =>
    raw
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSaved(false);
    try {
      const updated = await updatePreferences({
        preferred_categories: categories,
        opportunity_interests: splitList(opportunityText),
        technology_interests: splitList(techText),
        career_domains: splitList(careerText),
        learning_interests: splitList(learningText),
      });
      ctx.setPreferences(updated);
      setSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save preferences.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <p className="micro-label">Personalization</p>
        <h1 className="mt-1 text-xl font-semibold tracking-tight text-[var(--color-text-primary)]">
          My Interests & Preferences
        </h1>
      </div>

      <Card>
        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <p className="micro-label mb-2">Preferred Announcement Categories</p>
            <div className="flex flex-wrap gap-2">
              {(Object.keys(CATEGORY_META) as AnnouncementCategorySlug[]).map((slug) => {
                const active = categories.includes(slug);
                return (
                  <button
                    key={slug}
                    type="button"
                    aria-pressed={active}
                    onClick={() => toggleCategory(slug)}
                    className={`rounded-[var(--radius-full)] px-3 py-1.5 text-xs font-medium transition-colors ${
                      active
                        ? "bg-[var(--color-text-primary)] text-[var(--color-bg-canvas)]"
                        : "bg-[var(--color-bg-subtle)] text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]"
                    }`}
                  >
                    {CATEGORY_META[slug].label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="pref-opportunity" className="micro-label block">
                Opportunity Interests
              </label>
              <input
                id="pref-opportunity"
                type="text"
                placeholder="Hackathons, GSoC, Fellowships"
                value={opportunityText}
                onChange={(e) => setOpportunityText(e.target.value)}
                className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm text-[var(--color-text-primary)]"
              />
            </div>

            <div>
              <label htmlFor="pref-tech" className="micro-label block">
                Technology Interests
              </label>
              <input
                id="pref-tech"
                type="text"
                placeholder="AI Systems, Cloud, TypeScript"
                value={techText}
                onChange={(e) => setTechText(e.target.value)}
                className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm text-[var(--color-text-primary)]"
              />
            </div>

            <div>
              <label htmlFor="pref-career" className="micro-label block">
                Career Domains
              </label>
              <input
                id="pref-career"
                type="text"
                placeholder="Backend Engineering, Product"
                value={careerText}
                onChange={(e) => setCareerText(e.target.value)}
                className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm text-[var(--color-text-primary)]"
              />
            </div>

            <div>
              <label htmlFor="pref-learning" className="micro-label block">
                Learning Interests
              </label>
              <input
                id="pref-learning"
                type="text"
                placeholder="Distributed Systems, Open Source"
                value={learningText}
                onChange={(e) => setLearningText(e.target.value)}
                className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm text-[var(--color-text-primary)]"
              />
            </div>
          </div>

          {error ? (
            <p role="alert" className="text-xs font-medium text-[var(--color-danger)]">
              {error}
            </p>
          ) : null}

          {saved ? (
            <p className="text-xs font-medium text-[var(--color-success)]">
              Preferences saved to PostgreSQL.
            </p>
          ) : null}

          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={saving}
              className="tactile-primary rounded-[var(--radius-md)] bg-[var(--color-accent)] px-4 py-2 text-xs font-medium text-white hover:bg-[var(--color-accent-hover)] disabled:opacity-50"
            >
              {saving ? "Saving…" : "Save Preferences"}
            </button>
          </div>
        </form>
      </Card>
    </div>
  );
}
