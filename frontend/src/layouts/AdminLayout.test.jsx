import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import { AdminLayout } from "./AdminLayout";

test("provides icon-labelled links back to league and FPL workspaces", () => {
  render(
    <MemoryRouter initialEntries={["/admin"]}>
      <ThemeProvider>
        <AuthProvider>
          <AdminLayout />
        </AuthProvider>
      </ThemeProvider>
    </MemoryRouter>,
  );

  expect(screen.getByRole("link", { name: "Premier League" })).toHaveAttribute("href", "/");
  expect(screen.getByRole("link", { name: "Fantasy Premier League" })).toHaveAttribute("href", "/fpl");
  expect(screen.getByRole("navigation", { name: "Administration" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "System Overview" })).toHaveAttribute("href", "/admin");
});
