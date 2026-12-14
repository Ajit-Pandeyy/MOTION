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

describe("MOTION Phase 4 Milestone 1 Dashboard Shell", () => {
  it("renders the landing page with brand and tagline", () => {
    renderWithProviders("/");
    expect(screen.getByText("MOTION")).toBeInTheDocument();
    expect(screen.getByText("Stay in the motion.")).toBeInTheDocument();
  });

  it("renders the 3-column dashboard shell with sidebar, overview feed, and contextual panel", () => {
    renderWithProviders("/dashboard");
    expect(screen.getByRole("navigation", { name: /primary navigation/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /^overview$/i })).toBeInTheDocument();
    expect(screen.getByRole("complementary", { name: /contextual information panel/i })).toBeInTheDocument();
    expect(screen.getAllByText("Upcoming Deadlines").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Recently Saved").length).toBeGreaterThanOrEqual(1);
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

  it("filters announcements in the main feed by search query", () => {
    renderWithProviders("/dashboard");
    const search = screen.getByRole("searchbox", { name: /search announcements/i });
    fireEvent.change(search, { target: { value: "GSoC" } });
    const main = screen.getByRole("main");
    expect(within(main).getByText(/Google Summer of Code/i)).toBeInTheDocument();
    expect(within(main).queryByText(/Hack Sprint 3.0/i)).not.toBeInTheDocument();
  });
});
