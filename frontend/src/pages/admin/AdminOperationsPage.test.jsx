import { act, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";
import { AuthProvider } from "../../context/AuthContext";
import { api } from "../../services/api";
import { AdminOperationsPage } from "./AdminOperationsPage";

vi.mock("../../services/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    download: vi.fn(),
  },
}));

function renderNotifications() {
  return render(
    <MemoryRouter initialEntries={["/admin/notifications"]}>
      <AuthProvider>
        <Routes>
          <Route path="/admin/:module" element={<AdminOperationsPage />} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  localStorage.clear();
  vi.clearAllMocks();
});

test("shows loading then empty state for notifications", async () => {
  let resolveRequest;
  api.get.mockImplementation(() => new Promise((resolve) => { resolveRequest = resolve; }));
  renderNotifications();

  expect(screen.getByText("Loading notifications...")).toBeInTheDocument();
  await act(async () => resolveRequest({ items: [], total: 0 }));
  expect(await screen.findByText("You have no notifications.")).toBeInTheDocument();
});

test("shows the notification API error", async () => {
  api.get.mockRejectedValue(new Error("Notifications are unavailable"));
  renderNotifications();

  expect(await screen.findByText("Notifications are unavailable")).toBeInTheDocument();
});
