import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { PlayerAvatar } from "./components/PlayerAvatar";
import { ThemeProvider } from "./context/ThemeContext";
import { AuthProvider } from "./context/AuthContext";
import App from "./App";

test("renders EPL STATLINE overview", async () => {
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
  expect(await screen.findByRole("heading", { name: "Overview" })).toBeInTheDocument();
});

test("shows an FPL link in the landing-page navigation", async () => {
  render(
    <MemoryRouter>
      <ThemeProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </ThemeProvider>
    </MemoryRouter>,
  );
  expect(await screen.findByRole("link", { name: "FPL" })).toHaveAttribute("href", "/fpl");
});

test("renders calculated league standings", async () => {
  render(
    <MemoryRouter initialEntries={["/standings"]}>
      <ThemeProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </ThemeProvider>
    </MemoryRouter>,
  );
  expect(await screen.findByRole("heading", { name: "League Standings" })).toBeInTheDocument();
  expect(await screen.findByText("Arsenal")).toBeInTheDocument();
  expect(await screen.findByText("3")).toBeInTheDocument();
});

test("renders the match predictions page", async () => {
  render(
    <MemoryRouter initialEntries={["/predictions"]}>
      <ThemeProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </ThemeProvider>
    </MemoryRouter>,
  );
  expect(await screen.findByRole("heading", { name: "Predictions" })).toBeInTheDocument();
  expect(screen.getByText(/Estimates from this season's actual scores/)).toBeInTheDocument();
});

test("shows player photos and falls back to initials when the photo fails", () => {
  const { rerender } = render(<PlayerAvatar name="Erling Haaland" photoUrl="https://example.test/haaland.png" />);
  const photo = screen.getByRole("img", { name: "Erling Haaland" });
  expect(photo).toHaveAttribute("src", "https://example.test/haaland.png");

  fireEvent.error(photo);
  expect(screen.queryByRole("img", { name: "Erling Haaland" })).not.toBeInTheDocument();
  expect(screen.getByText("E")).toBeInTheDocument();

  rerender(<PlayerAvatar name="Erling Haaland" />);
  expect(screen.getByText("E")).toBeInTheDocument();
});

test("renders upcoming fixtures and previous results", async () => {
  render(
    <MemoryRouter initialEntries={["/fixtures"]}>
      <ThemeProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </ThemeProvider>
    </MemoryRouter>,
  );
  expect(await screen.findByRole("heading", { name: "Upcoming Fixtures" })).toBeInTheDocument();
  expect(await screen.findByText("Arsenal", { selector: ".club-label strong" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Results" }));
  expect(await screen.findByRole("heading", { name: "Recent Results" })).toBeInTheDocument();
  expect(await screen.findByText("2 - 1")).toBeInTheDocument();
});

test("shows club crests in the club directory", async () => {
  render(
    <MemoryRouter initialEntries={["/clubs"]}>
      <ThemeProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </ThemeProvider>
    </MemoryRouter>,
  );
  expect(await screen.findByAltText("Arsenal crest")).toHaveAttribute("src", "https://example.test/arsenal.png");
});
