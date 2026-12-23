import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, vi } from "vitest";
import { api } from "../../services/api";
import { AuthProvider } from "../../context/AuthContext";
import { ThemeProvider } from "../../context/ThemeContext";
import { useAuth } from "../../context/AuthContext";
import { AuthNotice } from "../../components/AuthNotice";
import { AuthPage } from "./AuthPage";

afterEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

function renderRegistrationPage() {
  return render(
    <MemoryRouter initialEntries={["/register"]}>
      <ThemeProvider>
        <AuthProvider>
          <AuthNotice />
          <Routes>
            <Route path="/register" element={<AuthPage mode="register" />} />
            <Route path="/" element={<div>Match centre</div>} />
          </Routes>
        </AuthProvider>
      </ThemeProvider>
    </MemoryRouter>,
  );
}

test("requires matching passwords and lets the user preview both entries", async () => {
  const registerRequest = vi.spyOn(api, "post").mockResolvedValue({
    access_token: "test-token",
    user: { id: 1, username: "new_user", email: "new@example.com" },
  });
  renderRegistrationPage();

  fireEvent.change(screen.getByLabelText("Username"), { target: { value: "new_user" } });
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "new@example.com" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "securepass1" } });
  fireEvent.change(screen.getByLabelText("Repeat password"), { target: { value: "different1" } });

  fireEvent.click(screen.getByRole("button", { name: "Show password" }));
  expect(screen.getByLabelText("Password")).toHaveAttribute("type", "text");
  fireEvent.click(screen.getByRole("button", { name: "Show repeated password" }));
  expect(screen.getByLabelText("Repeat password")).toHaveAttribute("type", "text");

  fireEvent.click(screen.getByRole("button", { name: "Create account" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Passwords do not match.");
  expect(registerRequest).not.toHaveBeenCalled();

  fireEvent.change(screen.getByLabelText("Repeat password"), { target: { value: "securepass1" } });
  fireEvent.click(screen.getByRole("button", { name: "Create account" }));
  await waitFor(() => expect(registerRequest).toHaveBeenCalledWith("/auth/register", {
    username: "new_user",
    email: "new@example.com",
    password: "securepass1",
  }));
  expect(await screen.findByRole("status")).toHaveTextContent("Account created successfully");
});

function LogoutAction() {
  const { logout } = useAuth();
  return <button type="button" onClick={logout}>End session</button>;
}

test("shows themed feedback after login and logout", async () => {
  vi.spyOn(api, "post").mockResolvedValue({
    access_token: "test-token",
    user: { id: 2, username: "matchday_user", email: "matchday@example.com" },
  });
  render(
    <MemoryRouter initialEntries={["/login"]}>
      <ThemeProvider>
        <AuthProvider>
          <AuthNotice />
          <Routes>
            <Route path="/login" element={<AuthPage mode="login" />} />
            <Route path="/" element={<div>Match centre</div>} />
          </Routes>
          <LogoutAction />
        </AuthProvider>
      </ThemeProvider>
    </MemoryRouter>,
  );

  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "matchday@example.com" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "securepass1" } });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByRole("status")).toHaveTextContent("Signed in successfully");

  fireEvent.click(screen.getByRole("button", { name: "End session" }));
  expect(await screen.findByRole("status")).toHaveTextContent("You are signed out");
});
