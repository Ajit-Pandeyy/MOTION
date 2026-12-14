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

function mockApiFetch(items = SAMPLE_API_ITEMS, shouldFail = false) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const url = typeof input === "string" ? input : input.toString();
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

describe("MOTION Phase 4 Milestone 2 API Integration", () => {
  beforeEach(() => {
    mockApiFetch();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders the editorial landing page with custom MOTION wordmark and sections", () => {
    renderWithProviders("/");
    expect(screen.getAllByRole("img", { name: "MOTION" }).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByRole("heading", { name: /stay ahead of what's happening\./i })).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: /explore motion/i }).length).toBeGreaterThanOrEqual(1);
  });

  it("loads Overview announcements from the API after showing loading state", async () => {
    renderWithProviders("/dashboard");
    expect(screen.getByText(/loading campus announcements/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /your next moves/i })).toBeInTheDocument();
    });
    expect(screen.getAllByText(/Spring Buildathon 2027/i).length).toBeGreaterThanOrEqual(1);
  });

  it("shows empty state when API returns zero announcements", async () => {
    vi.restoreAllMocks();
    mockApiFetch([]);
    renderWithProviders("/dashboard");
    await waitFor(() => {
      expect(screen.getByText(/no published announcements yet/i)).toBeInTheDocument();
    });
  });

  it("shows error state with retry when API fails", async () => {
    vi.restoreAllMocks();
    mockApiFetch([], true);
    renderWithProviders("/dashboard");
    await waitFor(() => {
      expect(screen.getByText(/unable to load announcements/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: /retry/i })).toBeInTheDocument();
  });

  it("filters All Updates via API search query", async () => {
    renderWithProviders("/announcements");
    await waitFor(() => {
      expect(within(screen.getByRole("main")).getByText(/Spring Buildathon 2027/i)).toBeInTheDocument();
    });
    const search = screen.getByRole("searchbox", { name: /search announcements/i });
    fireEvent.change(search, { target: { value: "GSoC" } });
    await waitFor(() => {
      const main = screen.getByRole("main");
      expect(within(main).getByText(/Open Source & GSoC 2027/i)).toBeInTheDocument();
      expect(within(main).queryByText(/Spring Buildathon 2027/i)).not.toBeInTheDocument();
    });
  });

  it("toggles between light and dark themes", async () => {
    renderWithProviders("/dashboard");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /your next moves/i })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /switch to dark theme/i }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
  });

  it("renders /typography-preview intact", () => {
    renderWithProviders("/typography-preview");
    for (const name of ["Syncopate", "Michroma", "Audiowide", "Chakra Petch", "Oxanium"]) {
      expect(screen.getByRole("heading", { name })).toBeInTheDocument();
    }
  });
});
