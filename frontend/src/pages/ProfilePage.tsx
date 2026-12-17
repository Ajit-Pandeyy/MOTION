import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { updateProfile } from "../api/user";
import type { DashboardShellContext } from "../components/layout/DashboardShell";
import { Card } from "../components/ui/Card";
import { StateBlock } from "../components/ui/StateBlock";

interface ProfilePageProps {
  ctx: DashboardShellContext;
}

export function ProfilePage({ ctx }: ProfilePageProps) {
  const [fullName, setFullName] = useState("");
  const [degreeProgram, setDegreeProgram] = useState("");
  const [branch, setBranch] = useState("");
  const [academicYear, setAcademicYear] = useState("");
  const [semester, setSemester] = useState("");
  const [graduationYear, setGraduationYear] = useState("");
  const [skillsText, setSkillsText] = useState("");
  const [careerGoals, setCareerGoals] = useState("");

  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [savedSuccess, setSavedSuccess] = useState(false);

  useEffect(() => {
    if (!ctx.profile) return;
    setFullName(ctx.profile.full_name || "");
    setDegreeProgram(ctx.profile.degree_program || "");
    setBranch(ctx.profile.branch || "");
    setAcademicYear(ctx.profile.academic_year ? String(ctx.profile.academic_year) : "");
    setSemester(ctx.profile.semester ? String(ctx.profile.semester) : "");
    setGraduationYear(ctx.profile.graduation_year ? String(ctx.profile.graduation_year) : "");
    setSkillsText((ctx.profile.skills || []).join(", "));
    setCareerGoals(ctx.profile.career_goals || "");
  }, [ctx.profile]);

  if (ctx.userLoading) {
    return (
      <StateBlock
        eyebrow="Loading"
        title="Loading student profile"
        description="Fetching your persisted profile from the MOTION backend."
      />
    );
  }

  if (!ctx.isAuthenticated) {
    return (
      <div className="mx-auto max-w-3xl space-y-4">
        <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">My Profile</h1>
        <StateBlock
          eyebrow="Authentication Required"
          title="Sign in to manage your student profile"
          description="Profile updates are persisted per authenticated student account. Connect your college account in Settings once Entra ID is configured."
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

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaveError(null);
    setSavedSuccess(false);

    try {
      const updated = await updateProfile({
        full_name: fullName.trim() || undefined,
        degree_program: degreeProgram.trim() || null,
        branch: branch.trim() || null,
        academic_year: academicYear ? Number(academicYear) : null,
        semester: semester ? Number(semester) : null,
        graduation_year: graduationYear ? Number(graduationYear) : null,
        skills: skillsText
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        career_goals: careerGoals.trim() || null,
      });
      ctx.setProfile(updated);
      setSavedSuccess(true);
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Failed to save profile.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <p className="micro-label">Student Profile</p>
        <h1 className="mt-1 text-xl font-semibold tracking-tight text-[var(--color-text-primary)]">
          My Profile
        </h1>
        {ctx.profile ? (
          <p className="mt-1 text-xs text-[var(--color-text-muted)]">
            {ctx.profile.institution_name}
          </p>
        ) : null}
      </div>

      <Card>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="profile-name" className="micro-label block">
                Full Name
              </label>
              <input
                id="profile-name"
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm text-[var(--color-text-primary)]"
              />
            </div>

            <div>
              <label htmlFor="profile-degree" className="micro-label block">
                Degree / Program
              </label>
              <input
                id="profile-degree"
                type="text"
                placeholder="e.g., B.Tech"
                value={degreeProgram}
                onChange={(e) => setDegreeProgram(e.target.value)}
                className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm text-[var(--color-text-primary)]"
              />
            </div>

            <div>
              <label htmlFor="profile-branch" className="micro-label block">
                Branch
              </label>
              <input
                id="profile-branch"
                type="text"
                placeholder="e.g., CSE"
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm text-[var(--color-text-primary)]"
              />
            </div>

            <div>
              <label htmlFor="profile-year" className="micro-label block">
                Academic Year (1–5)
              </label>
              <input
                id="profile-year"
                type="number"
                min={1}
                max={5}
                value={academicYear}
                onChange={(e) => setAcademicYear(e.target.value)}
                className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm text-[var(--color-text-primary)]"
              />
            </div>

            <div>
              <label htmlFor="profile-semester" className="micro-label block">
                Semester (1–8)
              </label>
              <input
                id="profile-semester"
                type="number"
                min={1}
                max={8}
                value={semester}
                onChange={(e) => setSemester(e.target.value)}
                className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm text-[var(--color-text-primary)]"
              />
            </div>

            <div>
              <label htmlFor="profile-grad" className="micro-label block">
                Graduation Year
              </label>
              <input
                id="profile-grad"
                type="number"
                min={2020}
                max={2035}
                value={graduationYear}
                onChange={(e) => setGraduationYear(e.target.value)}
                className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm text-[var(--color-text-primary)]"
              />
            </div>
          </div>

          <div>
            <label htmlFor="profile-skills" className="micro-label block">
              Skills (comma-separated)
            </label>
            <input
              id="profile-skills"
              type="text"
              placeholder="Python, React, PostgreSQL"
              value={skillsText}
              onChange={(e) => setSkillsText(e.target.value)}
              className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm text-[var(--color-text-primary)]"
            />
          </div>

          <div>
            <label htmlFor="profile-goals" className="micro-label block">
              Career Goals
            </label>
            <textarea
              id="profile-goals"
              rows={3}
              value={careerGoals}
              onChange={(e) => setCareerGoals(e.target.value)}
              className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm text-[var(--color-text-primary)]"
            />
          </div>

          {saveError ? (
            <p role="alert" className="text-xs font-medium text-[var(--color-danger)]">
              {saveError}
            </p>
          ) : null}

          {savedSuccess ? (
            <p className="text-xs font-medium text-[var(--color-success)]">
              Profile saved to PostgreSQL.
            </p>
          ) : null}

          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={saving}
              className="tactile-primary rounded-[var(--radius-md)] bg-[var(--color-accent)] px-4 py-2 text-xs font-medium text-white hover:bg-[var(--color-accent-hover)] disabled:opacity-50"
            >
              {saving ? "Saving…" : "Save Profile"}
            </button>
          </div>
        </form>
      </Card>
    </div>
  );
}
