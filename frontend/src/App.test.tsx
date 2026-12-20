import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "./App";
import { ThemeProvider } from "./context/ThemeContext";

const SAMPLE_API_ITEMS = [
  {
    id: "11111111-1111-1111-1111-111111111111",
    title: "Spring Buildathon 2027 — 36-Hour Campus Hackathon",
    description: "Inter-departmental 36-hour hackathon.",
    organizer: "Innovation & Coding Council",
    category: "hackathons_competitions",
    subcategory: "hackathon",
    registration_url: "https://events.demo.college.edu/spring-buildathon",
    start_at: "2027-01-10T00:00:00Z",
    end_at: "2027-01-12T00:00:00Z",
    deadline_at: "2026-12-28T00:00:00Z",
    timing_raw_text: "Dec 28, 2026",
    location: "Central Auditorium",
    mode: "offline",
    eligibility_text: "All students",
    branches: [],
    years: [],
    semesters: [],
    tags: ["hackathon"],
    visibility: "PUBLIC",
    published_at: "2026-12-14T10:00:00Z",
  },
  {
    id: "22222222-2222-2222-2222-222222222222",
    title: "Open Source & GSoC 2027 Proposal Clinic",
    description: "Weekly open-source mentorship.",
    organizer: "Open Source Guild",
    category: "career_opportunities",
    subcategory: "open_source",
    registration_url: "https://oss.demo.college.edu/gsoc",
    start_at: null,
    end_at: null,
    deadline_at: "2026-12-30T00:00:00Z",
    timing_raw_text: "Dec 30, 2026",
    location: "Online",
    mode: "online",
    eligibility_text: "All students",
    branches: [],
    years: [],
    semesters: [],
    tags: ["open_source", "gsoc"],
    visibility: "PUBLIC",
    published_at: "2026-12-13T10:00:00Z",
  },
];

interface MockOptions {
  items?: typeof SAMPLE_API_ITEMS;
  shouldFail?: boolean;
  authenticated?: boolean;
  role?: "student" | "moderator" | "admin";
  accountStatus?: "pending_approval" | "approved" | "rejected" | "suspended";
  bookmarkFail?: boolean;
  recFail?: boolean;
  loginFail?: boolean;
}

function mockApiFetch(opts: MockOptions = {}) {
  const {
    items = SAMPLE_API_ITEMS,
    shouldFail = false,
    authenticated = false,
    role = "student",
    accountStatus = "approved",
    bookmarkFail = false,
    recFail = false,
    loginFail = false,
  } = opts;
  let isAuthed = authenticated;
  let status = accountStatus;
  let savedIds = ["11111111-1111-1111-1111-111111111111"];
  let profile = {
    full_name: "Ajit Pandey",
    institution_name: "ABES",
    degree_program: "B.Tech",
    branch: "CSE",
    academic_year: 3,
    semester: 6,
    graduation_year: 2027,
    skills: ["Python", "React"],
    career_goals: "Backend systems",
    updated_at: "2026-12-14T10:00:00Z",
  };
  let prefs = {
    preferred_categories: ["hackathons_competitions"],
    opportunity_interests: ["Hackathons"],
    technology_interests: ["Python"],
    career_domains: ["Backend"],
    learning_interests: ["Distributed Systems"],
  };

  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = typeof input === "string" ? input : input.toString();
    const method = (init?.method || "GET").toUpperCase();

    if (url.includes("/api/v1/auth/csrf")) {
      return new Response(JSON.stringify({ csrf_token: "tok" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }

    if (url.includes("/api/v1/auth/register")) {
      return new Response(
        JSON.stringify({
          status: "pending_approval",
          message: "Registration submitted. Your account is awaiting administrator approval.",
        }),
        { status: 201, headers: { "Content-Type": "application/json" } }
      );
    }

    if (url.includes("/api/v1/auth/login")) {
      if (loginFail) {
        return new Response(JSON.stringify({ error: { message: "Invalid email or password." } }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        });
      }
      isAuthed = true;
      return new Response(
        JSON.stringify({
          id: "u1",
          email: "ajit@abes.ac.in",
          display_name: profile.full_name,
          role,
          account_status: status,
          institution_id: "i1",
          csrf_token: "tok",
          has_connected_mailbox: false,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }

    if (url.includes("/api/v1/auth/logout")) {
      isAuthed = false;
      return new Response(JSON.stringify({ status: "logged_out" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }

    if (url.includes("/api/v1/auth/me")) {
      if (!isAuthed) {
        return new Response(JSON.stringify({ error: { message: "Unauthorized" } }), { status: 401 });
      }
      return new Response(
        JSON.stringify({
          id: "u1",
          email: "ajit@abes.ac.in",
          display_name: profile.full_name,
          role,
          account_status: status,
          institution_id: "i1",
          csrf_token: "tok",
          has_connected_mailbox: false,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }

    if (url.includes("/api/v1/profile")) {
      if (method === "PATCH" && init?.body) {
        const patch = JSON.parse(String(init.body));
        profile = { ...profile, ...patch };
      }
      return new Response(JSON.stringify(profile), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }

    if (url.includes("/api/v1/preferences")) {
      if (method === "PUT" && init?.body) {
        prefs = JSON.parse(String(init.body));
      }
      return new Response(JSON.stringify(prefs), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }

    if (url.includes("/api/v1/bookmarks")) {
      if (bookmarkFail && method !== "GET") {
        return new Response(JSON.stringify({ error: { message: "Bookmark API failed" } }), {
          status: 500,
          headers: { "Content-Type": "application/json" },
        });
      }
      const idMatch = url.match(/\/api\/v1\/bookmarks\/([^/?]+)/);
      if (method === "POST" && idMatch) {
        const targetId = idMatch[1];
        if (!savedIds.includes(targetId)) savedIds = [targetId, ...savedIds];
        const found = items.find((i) => i.id === targetId) || items[0];
        return new Response(
          JSON.stringify({ announcement_id: targetId, created_at: "2026-12-14T10:00:00Z", announcement: found }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (method === "DELETE" && idMatch) {
        savedIds = savedIds.filter((x) => x !== idMatch[1]);
        return new Response(JSON.stringify({ status: "removed" }), { status: 200 });
      }
      const bmItems = items
        .filter((i) => savedIds.includes(i.id))
        .map((a) => ({ announcement_id: a.id, created_at: "2026-12-14T10:00:00Z", announcement: a }));
      return new Response(JSON.stringify({ items: bmItems, total: bmItems.length }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }

    if (shouldFail) {
      return new Response(JSON.stringify({ error: { message: "Backend unavailable" } }), {
        status: 503,
        headers: { "Content-Type": "application/json" },
      });
    }
    if (url.includes("/api/v1/announcements/upcoming")) {
      return new Response(JSON.stringify(items), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }
    if (url.includes("/api/v1/announcements")) {
      const parsed = new URL(url, "http://localhost");
      const q = (parsed.searchParams.get("q") || "").toLowerCase();
      const filtered = q
        ? items.filter((i) => `${i.title} ${i.description}`.toLowerCase().includes(q))
        : items;
      return new Response(
        JSON.stringify({
          items: filtered,
          pagination: {
            page: 1,
            page_size: 20,
            total_items: filtered.length,
            total_pages: 1,
            has_next: false,
            has_prev: false,
          },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }
    if (url.includes("/api/v1/admin/overview")) {
      return new Response(
        JSON.stringify({
          role,
          total_students: role === "admin" ? 12 : null,
          pending_approvals: role === "admin" ? 1 : null,
          approved_students: role === "admin" ? 10 : null,
          suspended_students: role === "admin" ? 1 : null,
          unverified_cohort_students: role === "admin" ? 3 : null,
          pending_candidates: 1,
          published_announcements: 2,
          recent_actions: [],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }

    if (url.includes("/api/v1/admin/students")) {
      return new Response(
        JSON.stringify({
          items: [
            {
              id: "stu-1",
              email: "pending@abes.ac.in",
              display_name: "Pending Applicant",
              role: "student",
              account_status: "pending_approval",
              cohort_verified: false,
              branch: null,
              academic_year: null,
              semester: null,
              graduation_year: null,
              created_at: "2026-12-14T10:00:00Z",
              approved_at: null,
              last_login_at: null,
            },
          ],
          pagination: { page: 1, page_size: 20, total_items: 1, total_pages: 1, has_next: false, has_prev: false },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }

    if (url.includes("/api/v1/admin/candidates")) {
      return new Response(
        JSON.stringify({
          items: [
            {
              id: "cand-1",
              title: "Synthetic Admin Candidate",
              description: "Test candidate",
              organizer: "Tech Club",
              category: "hackathons_competitions",
              subcategory: "hackathon",
              registration_url: null,
              start_at: null,
              end_at: null,
              deadline_at: null,
              timing_raw_text: null,
              location: null,
              mode: null,
              eligibility_text: null,
              branches: [],
              years: [],
              semesters: [],
              tags: [],
              confidence: 0.9,
              privacy_flags: [],
              review_status: "pending",
              created_at: "2026-12-14T10:00:00Z",
            },
          ],
          pagination: { page: 1, page_size: 25, total_items: 1, total_pages: 1, has_next: false, has_prev: false },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }

    if (url.includes("/api/v1/admin/imports")) {
      return new Response(
        JSON.stringify([
          {
            id: "batch-1",
            source_type: "manual_import",
            status: "completed",
            submitted_count: 2,
            accepted_count: 1,
            duplicate_count: 1,
            filtered_count: 0,
            processed_count: 1,
            failed_count: 0,
            candidates_created_count: 1,
            file_results: [
              { filename: "hack.eml", status: "queued", detail: null, source_message_id: "s1" },
              { filename: "dup.eml", status: "duplicate", detail: "Duplicate file", source_message_id: null },
            ],
            created_at: "2026-12-14T10:00:00Z",
            completed_at: "2026-12-14T10:01:00Z",
          },
        ]),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }

    if (url.includes("/api/v1/mail-connections/status")) {
      return new Response(
        JSON.stringify({ configured: false, mock_mode: true, has_connection: false }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }

    if (url.includes("/api/v1/mail-connections")) {
      return new Response(JSON.stringify([]), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }

    if (url.includes("/api/v1/recommendations/next-moves")) {
      if (recFail) {
        return new Response(JSON.stringify({ error: { message: "Recommendation service error" } }), {
          status: 500,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(
        JSON.stringify(
          items.slice(0, 2).map((a, idx) => ({
            announcement: a,
            action_label: idx === 0 ? "Apply before deadline" : "Explore opportunity",
            reason:
              idx === 0
                ? "Recommended because it matches your Hackathons & Competitions preferences and has an approaching deadline."
                : "Recommended because it aligns with your Backend systems career goals.",
            score: idx === 0 ? 84.5 : 68.0,
            urgency: idx === 0 ? "soon" : "normal",
          }))
        ),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }

    if (url.includes("/api/v1/recommendations")) {
      if (recFail) {
        return new Response(JSON.stringify({ error: { message: "Recommendation service error" } }), {
          status: 500,
          headers: { "Content-Type": "application/json" },
        });
      }
      const parsed = new URL(url, "http://localhost");
      const q = (parsed.searchParams.get("q") || "").toLowerCase();
      const filtered = q
        ? items.filter((i) => `${i.title} ${i.description}`.toLowerCase().includes(q))
        : items;
      return new Response(
        JSON.stringify({
          items: filtered.map((a, idx) => ({
            announcement: a,
            relevance_score: idx === 0 ? 84.5 : 68.0,
            reasons: [
              idx === 0
                ? "Recommended because it matches your Hackathons & Competitions preferences and Python interests."
                : "Recommended because it aligns with your Backend systems career goals.",
            ],
            matched_criteria: idx === 0 ? ["hackathons_competitions", "Python"] : ["Backend systems"],
          })),
          pagination: {
            page: 1,
            page_size: 20,
            total_items: filtered.length,
            total_pages: 1,
            has_next: false,
            has_prev: false,
          },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }

    return new Response("{}", { status: 200 });
  });
}

function renderWithProviders(initialRoute: string) {
  return render(
    <ThemeProvider>
      <MemoryRouter initialEntries={[initialRoute]}>
        <AppRoutes />
      </MemoryRouter>
    </ThemeProvider>
  );
}

describe("MOTION Phase 4 Milestone 2 & 3 Integration", () => {
  beforeEach(() => {
    mockApiFetch();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders the editorial landing page with custom MOTION wordmark, CTAs, and synthetic preview", () => {
    renderWithProviders("/");
    expect(screen.getAllByRole("img", { name: "MOTION" }).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByRole("heading", { name: /stay ahead of what's happening\./i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /sign in/i })).toHaveAttribute("href", "/login");
    expect(screen.getByRole("link", { name: /get started/i })).toHaveAttribute("href", "/register");
  });

  it("redirects unauthenticated visitors from /dashboard to /login without fetching announcements", async () => {
    const fetchSpy = vi.restoreAllMocks();
    void fetchSpy;
    const spy = mockApiFetch({ authenticated: false });
    renderWithProviders("/dashboard");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /welcome back to motion/i })).toBeInTheDocument();
    });
    const announcementCalls = spy.mock.calls.filter((c) => String(c[0]).includes("/api/v1/announcements"));
    expect(announcementCalls.length).toBe(0);
  });

  it("redirects pending_approval users to /pending-approval and allows recheck and sign out", async () => {
    vi.restoreAllMocks();
    mockApiFetch({ authenticated: true, accountStatus: "pending_approval" });
    renderWithProviders("/dashboard");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /your account is awaiting approval\./i })).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: /recheck status/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /sign out/i }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /welcome back to motion/i })).toBeInTheDocument();
    });
  });

  it("validates @abes.ac.in on /register and handles /login errors and success", async () => {
    renderWithProviders("/register");
    fireEvent.change(screen.getByLabelText(/full name/i), { target: { value: "Ajit Pandey" } });
    fireEvent.change(screen.getByLabelText(/abes institutional email/i), { target: { value: "ajit@gmail.com" } });
    fireEvent.change(screen.getByLabelText(/^password/i), { target: { value: "long passphrase here" } });
    fireEvent.change(screen.getByLabelText(/confirm password/i), { target: { value: "long passphrase here" } });
    fireEvent.click(screen.getByRole("button", { name: /create account/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/@abes\.ac\.in/i);

    fireEvent.change(screen.getByLabelText(/abes institutional email/i), { target: { value: "ajit@abes.ac.in" } });
    fireEvent.click(screen.getByRole("button", { name: /create account/i }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /welcome back to motion/i })).toBeInTheDocument();
    });
  });

  it("shows login error on invalid credentials and navigates to /dashboard on approved login", async () => {
    vi.restoreAllMocks();
    mockApiFetch({ authenticated: false, loginFail: true });
    const { unmount } = renderWithProviders("/login");
    fireEvent.change(screen.getByLabelText(/institutional email/i), { target: { value: "ajit@abes.ac.in" } });
    fireEvent.change(screen.getByLabelText(/password/i), { target: { value: "wrong-pass" } });
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/invalid email or password/i);
    });
    unmount();

    vi.restoreAllMocks();
    mockApiFetch({ authenticated: false, accountStatus: "approved" });
    renderWithProviders("/login");
    fireEvent.change(screen.getByLabelText(/institutional email/i), { target: { value: "ajit@abes.ac.in" } });
    fireEvent.change(screen.getByLabelText(/password/i), { target: { value: "correct passphrase" } });
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /your next moves/i })).toBeInTheDocument();
    });
  });

  it("loads Overview announcements from the API for approved students", async () => {
    vi.restoreAllMocks();
    mockApiFetch({ authenticated: true });
    renderWithProviders("/dashboard");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /your next moves/i })).toBeInTheDocument();
    });
    expect(screen.getAllByText(/Spring Buildathon 2027/i).length).toBeGreaterThanOrEqual(1);
  });

  it("shows empty and error states when API returns empty or fails", async () => {
    vi.restoreAllMocks();
    mockApiFetch({ authenticated: true, items: [] });
    const { unmount } = renderWithProviders("/dashboard");
    await waitFor(() => {
      expect(screen.getByText(/no published announcements yet/i)).toBeInTheDocument();
    });
    unmount();

    vi.restoreAllMocks();
    mockApiFetch({ authenticated: true, items: [], shouldFail: true });
    renderWithProviders("/dashboard");
    await waitFor(() => {
      expect(screen.getByText(/unable to load announcements/i)).toBeInTheDocument();
    });
  });

  it("loads and updates authenticated student profile and preferences", async () => {
    vi.restoreAllMocks();
    mockApiFetch({ authenticated: true });
    const { unmount } = renderWithProviders("/profile");
    await waitFor(() => {
      expect(screen.getByDisplayValue("Ajit Pandey")).toBeInTheDocument();
    });
    fireEvent.change(screen.getByLabelText(/branch/i), { target: { value: "ECE" } });
    fireEvent.click(screen.getByRole("button", { name: /save profile/i }));
    await waitFor(() => {
      expect(screen.getByText(/profile saved to postgresql/i)).toBeInTheDocument();
    });
    unmount();

    vi.restoreAllMocks();
    mockApiFetch({ authenticated: true });
    renderWithProviders("/interests");
    await waitFor(() => {
      expect(screen.getByDisplayValue("Hackathons")).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /save preferences/i }));
    await waitFor(() => {
      expect(screen.getByText(/preferences saved to postgresql/i)).toBeInTheDocument();
    });
  });

  it("loads Saved bookmarks for authenticated user and surfaces API failure without local fallback", async () => {
    vi.restoreAllMocks();
    mockApiFetch({ authenticated: true, bookmarkFail: true });
    renderWithProviders("/saved");
    await waitFor(() => {
      expect(within(screen.getByRole("main")).getByText(/Spring Buildathon 2027/i)).toBeInTheDocument();
    });

    // Clicking unbookmark on failure shows alert and does NOT silently remove the bookmark
    const removeBtn = screen.getByRole("button", {
      name: /remove bookmark for spring buildathon 2027/i,
    });
    fireEvent.click(removeBtn);
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/bookmark api failed/i);
    });
    expect(within(screen.getByRole("main")).getByText(/Spring Buildathon 2027/i)).toBeInTheDocument();
  });

  it("filters All Updates via API search query, toggles themes, and logs out", async () => {
    vi.restoreAllMocks();
    mockApiFetch({ authenticated: true });
    renderWithProviders("/announcements");
    await waitFor(() => {
      expect(within(screen.getByRole("main")).getByText(/Spring Buildathon 2027/i)).toBeInTheDocument();
    });
    fireEvent.change(screen.getByRole("searchbox", { name: /search announcements/i }), {
      target: { value: "GSoC" },
    });
    await waitFor(() => {
      const main = screen.getByRole("main");
      expect(within(main).getByText(/Open Source & GSoC 2027/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /switch to dark theme/i }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");

    fireEvent.click(screen.getByRole("button", { name: /open user menu/i }));
    fireEvent.click(screen.getByRole("button", { name: /sign out/i }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /welcome back to motion/i })).toBeInTheDocument();
    });
  });

  it("loads authenticated personalized recommendations, reasons, and Next Moves on Overview", async () => {
    vi.restoreAllMocks();
    mockApiFetch({ authenticated: true });
    renderWithProviders("/dashboard");
    await waitFor(() => {
      expect(screen.getByText(/matches your Hackathons & Competitions preferences and Python interests/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/Apply before deadline/i)).toBeInTheDocument();
    expect(screen.getByText(/matches your Hackathons & Competitions preferences and has an approaching deadline/i)).toBeInTheDocument();
  });

  it("renders error and Retry when authenticated recommendation API fails", async () => {
    vi.restoreAllMocks();
    mockApiFetch({ authenticated: true, recFail: true });
    renderWithProviders("/dashboard");
    await waitFor(() => {
      expect(screen.getByText(/Unable to load announcements/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: /retry/i })).toBeInTheDocument();
  });

  it("hides Admin Console from students and enforces role routes for moderator vs admin", async () => {
    vi.restoreAllMocks();
    mockApiFetch({ authenticated: true, role: "student" });
    const { unmount } = renderWithProviders("/admin");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /your next moves/i })).toBeInTheDocument();
    });
    expect(screen.queryByRole("link", { name: /admin console/i })).not.toBeInTheDocument();
    unmount();

    vi.restoreAllMocks();
    mockApiFetch({ authenticated: true, role: "admin" });
    renderWithProviders("/admin");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /administrative overview/i })).toBeInTheDocument();
    });
    expect(screen.getByText(/pending approvals/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /approval queue/i })).toBeInTheDocument();
  });

  it("renders /admin/sources with manual import, unconfigured Entra status, and batch history", async () => {
    vi.restoreAllMocks();
    mockApiFetch({ authenticated: true, role: "admin" });
    renderWithProviders("/admin/sources");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /sources & email ingestion/i })).toBeInTheDocument();
    });
    await waitFor(() => {
      expect(screen.getByText(/entra unconfigured/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/completed/i)).toBeInTheDocument();
  });

  it("supports For Me, All Campus, and Upcoming Only tabs on All Updates", async () => {
    vi.restoreAllMocks();
    mockApiFetch({ authenticated: true });
    renderWithProviders("/announcements");
    await waitFor(() => {
      expect(
        screen.getByText(/matches your Hackathons & Competitions preferences and Python interests/i)
      ).toBeInTheDocument();
    });
    expect(screen.getByRole("tab", { name: /for me/i })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText(/relevance ranked/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /all campus/i }));
    await waitFor(() => {
      expect(screen.getByRole("tab", { name: /all campus/i })).toHaveAttribute("aria-selected", "true");
    });
    expect(screen.getByLabelText(/sort announcements/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /upcoming only/i }));
    await waitFor(() => {
      expect(screen.getByRole("tab", { name: /upcoming only/i })).toHaveAttribute("aria-selected", "true");
    });
  });

  it("renders poster indicator, detail modal gallery, and full-size viewer for visual announcements", async () => {
    vi.restoreAllMocks();
    const baseFetchSpy = mockApiFetch({ authenticated: true });
    const baseFetch = baseFetchSpy.getMockImplementation()!;
    baseFetchSpy.mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : String(input);
      if (url.includes("/api/v1/announcements") && !url.includes("/upcoming") && !url.includes("/categories")) {
        const posterItem = {
          id: "ann-poster-1",
          title: "Visual HackFest 2026",
          description: "HackFest with two extracted posters.",
          organizer: "ABES Tech",
          category: "hackathons_competitions",
          subcategory: "hackathon",
          registration_url: "https://abes.ac.in/hackfest",
          start_at: null,
          end_at: null,
          deadline_at: "2026-12-28T18:00:00Z",
          timing_raw_text: null,
          location: "ABES Auditorium",
          mode: "offline",
          eligibility_text: null,
          branches: [],
          years: [],
          semesters: [],
          tags: ["hackathon"],
          visibility: "PUBLIC",
          published_at: "2026-12-15T10:00:00Z",
          created_at: "2026-12-15T10:00:00Z",
          updated_at: "2026-12-15T10:00:00Z",
          media: [
            {
              id: "am-1",
              media_asset_id: "asset-1",
              url: "/api/v1/media/asset-1",
              content_type: "image/png",
              width: 800,
              height: 1000,
              is_primary: true,
              display_order: 0,
            },
            {
              id: "am-2",
              media_asset_id: "asset-2",
              url: "/api/v1/media/asset-2",
              content_type: "image/jpeg",
              width: 900,
              height: 900,
              is_primary: false,
              display_order: 1,
            },
          ],
        };
        if (url.includes("/api/v1/announcements/ann-poster-1")) {
          return new Response(JSON.stringify(posterItem), { status: 200 });
        }
        return new Response(
          JSON.stringify({
            items: [posterItem],
            pagination: { page: 1, page_size: 20, total_items: 1, total_pages: 1, has_next: false, has_prev: false },
          }),
          { status: 200 }
        );
      }
      return baseFetch(input, init);
    });

    renderWithProviders("/announcements");
    fireEvent.click(await screen.findByRole("tab", { name: /all campus/i }));
    await waitFor(() => {
      expect(screen.getByText("Visual HackFest 2026")).toBeInTheDocument();
    });
    expect(screen.getByText(/2 posters/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /^visual hackfest 2026$/i }));
    await waitFor(() => {
      expect(screen.getByRole("img", { name: /visual hackfest 2026 poster 1/i })).toHaveAttribute(
        "src",
        "/api/v1/media/asset-1"
      );
    });
    fireEvent.click(screen.getByRole("tab", { name: /view poster 2/i }));
    expect(screen.getByRole("img", { name: /visual hackfest 2026 poster 2/i })).toHaveAttribute(
      "src",
      "/api/v1/media/asset-2"
    );
    fireEvent.click(screen.getByRole("button", { name: /view poster full size/i }));
    expect(screen.getByRole("dialog", { name: /full size poster preview/i })).toBeInTheDocument();
  });

  it("supports Extracted Media selection in /admin/moderation and Media Backfill in /admin/sources", async () => {
    vi.restoreAllMocks();
    const baseFetchSpy = mockApiFetch({ authenticated: true, role: "admin" });
    const baseFetch = baseFetchSpy.getMockImplementation()!;
    let publishedBody: Record<string, unknown> | null = null;
    baseFetchSpy.mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : String(input);
      if (url.endsWith("/api/v1/admin/candidates?review_status=pending&page=1&page_size=25")) {
        return new Response(
          JSON.stringify({
            items: [
              {
                id: "cand-1",
                title: "Poster Event",
                description: "Event with poster",
                organizer: "ABES",
                category: "workshops_events",
                subcategory: null,
                registration_url: null,
                start_at: null,
                end_at: null,
                deadline_at: null,
                timing_raw_text: null,
                location: null,
                mode: null,
                eligibility_text: null,
                branches: [],
                years: [],
                semesters: [],
                tags: [],
                confidence: 0.9,
                privacy_flags: [],
                review_status: "pending",
                created_at: "2026-12-15T10:00:00Z",
              },
            ],
            pagination: { page: 1, page_size: 25, total_items: 1, total_pages: 1, has_next: false, has_prev: false },
          }),
          { status: 200 }
        );
      }
      if (url.endsWith("/api/v1/admin/candidates/cand-1")) {
        return new Response(
          JSON.stringify({
            id: "cand-1",
            title: "Poster Event",
            description: "Event with poster",
            organizer: "ABES",
            category: "workshops_events",
            subcategory: null,
            registration_url: null,
            start_at: null,
            end_at: null,
            deadline_at: null,
            timing_raw_text: null,
            location: null,
            mode: null,
            eligibility_text: null,
            branches: [],
            years: [],
            semesters: [],
            tags: [],
            confidence: 0.9,
            privacy_flags: [],
            review_status: "pending",
            created_at: "2026-12-15T10:00:00Z",
            source: null,
            media: [
              {
                media_asset_id: "m-poster",
                url: "/api/v1/media/m-poster",
                original_filename: "poster.png",
                content_type: "image/png",
                width: 800,
                height: 1000,
                is_likely_non_content: false,
                is_selected: false,
                is_primary: false,
                display_order: 0,
              },
              {
                media_asset_id: "m-logo",
                url: "/api/v1/media/m-logo",
                original_filename: "logo.jpg",
                content_type: "image/jpeg",
                width: 64,
                height: 64,
                is_likely_non_content: true,
                is_selected: false,
                is_primary: false,
                display_order: 1,
              },
            ],
          }),
          { status: 200 }
        );
      }
      if (url.endsWith("/api/v1/admin/candidates/cand-1/publish")) {
        publishedBody = JSON.parse(String(init?.body || "{}"));
        return new Response(JSON.stringify({ id: "ann-new", media: [] }), { status: 200 });
      }
      return baseFetch(input, init);
    });

    const { unmount } = renderWithProviders("/admin/moderation");
    fireEvent.click(await screen.findByRole("button", { name: /review & moderate/i }));
    await waitFor(() => {
      expect(screen.getByText(/extracted media/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/likely logo\/signature/i)).toBeInTheDocument();
    const selectButtons = screen.getAllByRole("button", { name: /^select$/i });
    fireEvent.click(selectButtons[0]);
    fireEvent.click(screen.getByRole("button", { name: /publish announcement/i }));
    await waitFor(() => {
      expect(publishedBody).not.toBeNull();
    });
    expect((publishedBody as Record<string, unknown> | null)?.selected_media_ids).toEqual(["m-poster"]);
    expect((publishedBody as Record<string, unknown> | null)?.primary_media_id).toEqual("m-poster");
    unmount();

    renderWithProviders("/admin/sources");
    await waitFor(() => {
      expect(screen.getByText(/media backfill \(enrich existing emails\)/i)).toBeInTheDocument();
    });
  });

  it("renders ThemeToggle, restored mobile sidebar drawer, dynamic avatar, and category redirect without preview clutter", async () => {
    vi.restoreAllMocks();
    mockApiFetch({ authenticated: false });
    const { unmount } = renderWithProviders("/");
    expect(screen.getAllByText(/ABES HackNova 2026/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByRole("navigation", { name: /mobile workspace navigation/i })).not.toBeInTheDocument();
    const toggle = screen.getByRole("button", { name: /switch to dark theme/i });
    expect(toggle).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: /switch to light theme/i })).toHaveAttribute("aria-pressed", "true");
    unmount();

    vi.restoreAllMocks();
    mockApiFetch({ authenticated: true });
    const { unmount: unmountDash } = renderWithProviders("/dashboard");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /your next moves/i })).toBeInTheDocument();
    });
    // Removed preview controls & messaging
    expect(screen.queryByLabelText(/preview as/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/preview mode/i)).not.toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: /mobile workspace navigation/i })).not.toBeInTheDocument();

    // Dynamic avatar initials (not hardcoded "PS")
    expect(screen.getByRole("button", { name: /open user menu/i })).not.toHaveTextContent("PS");

    // Restored mobile sidebar drawer
    fireEvent.click(screen.getByRole("button", { name: /open navigation menu/i }));
    const drawer = await screen.findByRole("dialog", { name: /navigation menu/i });
    expect(within(drawer).getByRole("link", { name: /all updates/i })).toHaveAttribute("href", "/announcements");
    unmountDash();

    // Category redirect /announcements/hackathons -> /discover/hackathons
    vi.restoreAllMocks();
    mockApiFetch({ authenticated: true });
    renderWithProviders("/announcements/hackathons");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /hackathons & competitions/i })).toBeInTheDocument();
    });
  });
});
