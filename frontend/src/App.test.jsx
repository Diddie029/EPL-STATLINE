import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { ThemeProvider } from "./context/ThemeContext";
import { AuthProvider } from "./context/AuthContext";
import App from "./App";

test("renders EPL STATLINE overview", () => {
  render(
    <MemoryRouter>
      <ThemeProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </ThemeProvider>
    </MemoryRouter>,
  );
  expect(screen.getAllByText("EPL").length).toBeGreaterThan(0);
  expect(screen.getByRole("heading", { name: "Overview" })).toBeInTheDocument();
});
