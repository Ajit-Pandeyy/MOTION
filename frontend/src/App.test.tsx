import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { AppRoutes } from "./App";

describe("MOTION App Foundation", () => {
  it("renders the landing page with brand and tagline", () => {
    render(
      <MemoryRouter initialEntries={["/"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(screen.getByText("MOTION")).toBeInTheDocument();
    expect(screen.getByText("Stay in the motion.")).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /college announcements, structured and calm/i })
    ).toBeInTheDocument();
  });

  it("renders the dashboard route inside the app shell", () => {
    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(screen.getByRole("navigation", { name: /primary navigation/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /student dashboard/i })).toBeInTheDocument();
  });
});
