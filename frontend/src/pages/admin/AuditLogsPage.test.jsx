import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, vi } from "vitest";
import App from "../../App";
import { AuthProvider } from "../../context/AuthContext";
import { ThemeProvider } from "../../context/ThemeContext";
import { api } from "../../services/api";

afterEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

function renderAdminPage() {
  localStorage.setItem("epl-statline-token", "test-token");
  return render(
    <MemoryRouter initialEntries={["/admin/audit-logs"]}>
      <ThemeProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </ThemeProvider>
    </MemoryRouter>,
  );
}

function auditEntry(id) {
  return {
    id,
    actor_user_id: 7,
    actor_role: "ADMIN",
    action: `admin.user.update.${id}`,
    resource_type: "user",
    resource_id: String(id),
    old_values: { role: "USER" },
    new_values: { role: "ANALYST" },
    reason: null,
    request_id: `request-${id}`,
    outcome: "SUCCESS",
    created_at: "2026-12-23T12:00:00Z",
  };
}

function configureApi({ user = { id: 7, username: "admin", role: "ADMIN" }, auditRequest }) {
  return vi.spyOn(api, "get").mockImplementation((path) => {
    if (path === "/auth/me") return Promise.resolve(user);
    if (path.startsWith("/admin/audit-logs")) return auditRequest(path);
    if (path === "/premier-league/overview") {
      return Promise.resolve({
        season: null,
        club_count: 0,
        player_count: 0,
        upcoming_fixtures: [],
        recent_results: [],
        latest_sync: null,
        standings_available: false,
      });
    }
    if (path === "/premier-league/standings") {
      return Promise.resolve({ available: false, items: [] });
    }
    return Promise.resolve({ items: [], total: 0, page: 1, page_size: 25 });
  });
}

test("shows loading state before audit records arrive", async () => {
  let resolveAudit;
  const pendingAudit = new Promise((resolve) => {
    resolveAudit = resolve;
  });
  configureApi({ auditRequest: () => pendingAudit });
  renderAdminPage();

  expect(await screen.findByText("Loading audit records...")).toBeInTheDocument();
  resolveAudit({ items: [], total: 0, page: 1, page_size: 25 });
  expect(await screen.findByText("No audit records match these filters.")).toBeInTheDocument();
});

test("shows empty and first-page pagination states", async () => {
  configureApi({
    auditRequest: () => Promise.resolve({ items: [], total: 0, page: 1, page_size: 25 }),
  });
  renderAdminPage();

  expect(await screen.findByText("No audit records match these filters.")).toBeInTheDocument();
  expect(screen.getByText("0 records · Page 1 of 1")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
});

test("shows API errors", async () => {
  configureApi({
    auditRequest: () => Promise.reject(new Error("Audit service unavailable")),
  });
  renderAdminPage();

  expect(await screen.findByRole("alert")).toHaveTextContent("Audit service unavailable");
});

test("paginates through audit records", async () => {
  const get = configureApi({
    auditRequest: (path) => {
      const requestedPage = new URLSearchParams(path.split("?")[1]).get("page");
      const id = requestedPage === "2" ? 26 : 1;
      return Promise.resolve({ items: [auditEntry(id)], total: 30, page: Number(requestedPage), page_size: 25 });
    },
  });
  renderAdminPage();

  expect(await screen.findByText("admin.user.update.1")).toBeInTheDocument();
  expect(screen.getByText("30 records · Page 1 of 2")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Next" }));
  expect(await screen.findByText("admin.user.update.26")).toBeInTheDocument();
  expect(get).toHaveBeenCalledWith(expect.stringContaining("page=2"));

  fireEvent.click(screen.getByRole("button", { name: "Previous" }));
  await waitFor(() => expect(screen.getByText("admin.user.update.1")).toBeInTheDocument());
});

test("redirects USER accounts away from audit logs", async () => {
  const get = configureApi({
    user: { id: 9, username: "regular", role: "USER" },
    auditRequest: () => Promise.resolve({ items: [], total: 0, page: 1, page_size: 25 }),
  });
  renderAdminPage();

  expect(await screen.findByRole("heading", { name: "Overview" })).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Audit Log" })).not.toBeInTheDocument();
  expect(get).not.toHaveBeenCalledWith(expect.stringContaining("/admin/audit-logs"));
});
