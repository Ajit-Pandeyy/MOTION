import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { AppRoutes } from "./App";
import { ThemeProvider } from "./context/ThemeContext";

function renderWithProviders(initialRoute: string) {
  return render(
    <ThemeProvider>
      <MemoryRouter initialEntries={[initialRoute]}>
        <AppRoutes />
      </MemoryRouter>
    </ThemeProvider>
  );
}

describe("MOTION Brand, Landing Page & Dashboard", () => {
  it("renders the editorial landing page with custom MOTION wordmark and sections", () => {
    renderWithProviders("/");
    expect(screen.getAllByRole("img", { name: "MOTION" }).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByRole("heading", { name: /stay ahead of what's happening\./i })).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: /explore motion/i }).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByRole("heading", { name: /what motion brings together\./i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /from scattered notices to clear next moves\./i })).toBeInTheDocument();
  });

  it("renders the personalized Overview home with greeting, snapshot, next moves, and picked for you", () => {
    renderWithProviders("/dashboard");
    expect(screen.getByRole("heading", { name: /good (morning|afternoon|evening), ajit\./i })).toBeInTheDocument();
    expect(screen.getByText("B.Tech CSE")).toBeInTheDocument();
    expect(screen.getByText("3rd Year · Sem 6")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /your next moves/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /picked for you/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /recent campus activity/i })).toBeInTheDocument();
    expect(screen.getByRole("complementary", { name: /contextual information panel/i })).toBeInTheDocument();
  });

  it("updates academic context and curated picks when switching mock student profiles", () => {
    renderWithProviders("/dashboard");
    const select = screen.getByLabelText(/preview as/i);
    fireEvent.change(select, { target: { value: "profile-ece-2" } });
    expect(screen.getByRole("heading", { name: /amisha\./i })).toBeInTheDocument();
    expect(screen.getByText("B.Tech ECE")).toBeInTheDocument();
    expect(screen.getByText("2nd Year · Sem 4")).toBeInTheDocument();
  });

  it("preserves All Updates as the full announcement browsing and filtering view", () => {
    renderWithProviders("/announcements");
    expect(screen.getByRole("heading", { name: /all updates/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /all categories/i })).toBeInTheDocument();
  });

  it("toggles between light and dark themes", () => {
    renderWithProviders("/dashboard");
    const themeBtn = screen.getByRole("button", { name: /switch to dark theme/i });
    fireEvent.click(themeBtn);
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    const lightBtn = screen.getByRole("button", { name: /switch to light theme/i });
    fireEvent.click(lightBtn);
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
  });

  it("filters Overview items by search query", () => {
    renderWithProviders("/dashboard");
    const search = screen.getByRole("searchbox", { name: /search announcements/i });
    fireEvent.change(search, { target: { value: "GSoC" } });
    const main = screen.getByRole("main");
    expect(within(main).getAllByText(/Google Summer of Code/i).length).toBeGreaterThanOrEqual(1);
    expect(within(main).queryByText(/Hack Sprint 3.0/i)).not.toBeInTheDocument();
  });

  it("renders all five self-hosted display font candidates on /typography-preview", () => {
    renderWithProviders("/typography-preview");
    for (const name of ["Syncopate", "Michroma", "Audiowide", "Chakra Petch", "Oxanium"]) {
      expect(screen.getByRole("heading", { name })).toBeInTheDocument();
    }
    expect(screen.getAllByText("Good afternoon, Ajit.").length).toBeGreaterThanOrEqual(5);
    expect(
      screen.getAllByText("Your campus. Your opportunities. Your next move.").length
    ).toBeGreaterThanOrEqual(5);
  });
});
