import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, vi } from "vitest";
import { api } from "../../services/api";
import { FplPage } from "./FplPage";
import { FplOptimizerPage } from "./FplOptimizerPage";
import { FplScoutPage } from "./FplScoutPage";

afterEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

const gameweeks = {
  items: [
    { id: 1, gameweek: 1, finished: true, is_current: false },
    { id: 2, gameweek: 2, finished: false, is_current: true },
  ],
  selected_gameweek: 2,
};

test("validates and links a public FPL manager ID", async () => {
  let linked = false;
  const manager = {
    fpl_manager_id: 12345,
    team_name: "Example XI",
    overall_points: 500,
    overall_rank: 2345,
    current_gameweek: 2,
    team_value: 1000,
    bank: 15,
  };
  vi.spyOn(api, "get").mockImplementation((path) => {
    if (path === "/fpl/events") return Promise.resolve(gameweeks);
    if (path === "/fpl/manager") {
      return linked ? Promise.resolve(manager) : Promise.reject(new Error("FPL manager link not found"));
    }
    if (path === "/fpl/manager/history") return Promise.resolve({ current: [] });
    if (path.startsWith("/fpl/manager/picks")) return Promise.resolve({ picks: [] });
    return Promise.reject(new Error(`Unexpected request: ${path}`));
  });
  const post = vi.spyOn(api, "post").mockImplementation(() => {
    linked = true;
    return Promise.resolve(manager);
  });

  render(
    <MemoryRouter>
      <FplPage />
    </MemoryRouter>,
  );
  const linkButton = await screen.findByRole("button", { name: "Look up and link" });
  fireEvent.change(await screen.findByLabelText("FPL manager ID"), { target: { value: "12345" } });
  fireEvent.click(linkButton);

  expect(await screen.findByRole("heading", { name: "Example XI" })).toBeInTheDocument();
  expect(post).toHaveBeenCalledWith("/fpl/manager", { fpl_manager_id: 12345 });
  expect(screen.getByRole("link", { name: "Open official FPL" })).toHaveAttribute(
    "href",
    "https://fantasy.premierleague.com/entry/12345/event/2",
  );
});

test("loads scout picks for the selected gameweek", async () => {
  const get = vi.spyOn(api, "get").mockImplementation((path) => {
    if (path === "/fpl/events") return Promise.resolve(gameweeks);
    if (path === "/fpl/scout-picks?gameweek=2") {
      return Promise.resolve({
        gameweek: 2,
        score_type: "estimate",
        explanation: "Projection details",
        picks: {
          GOALKEEPER: [{ player_id: 1, name: "Keeper", club: "Example", fixtures: [], projected_points: 5, score_type: "estimate" }],
          DEFENDER: [],
          MIDFIELDER: [],
          FORWARD: [],
        },
      });
    }
    return Promise.reject(new Error(`Unexpected request: ${path}`));
  });

  render(<FplScoutPage />);
  expect(await screen.findByText("Keeper")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Gameweek"), { target: { value: "1" } });
  await waitFor(() => expect(get).toHaveBeenCalledWith("/fpl/scout-picks?gameweek=1"));
});

test("shows both full-squad and linked-team optimization results", async () => {
  vi.spyOn(api, "get").mockImplementation((path) => {
    if (path === "/fpl/events") return Promise.resolve(gameweeks);
    if (path === "/fpl/optimizer?gameweek=2") {
      return Promise.resolve({
        gameweek: 2,
        explanation: "Estimates only",
        optimal_squad: {
          players: [{ player_id: 1, name: "Full squad player", position: "FORWARD", club: "Example", projected_points: 5, now_cost: 60 }],
          total_cost: 60,
          budget: 1000,
          projected_points: 5,
          captain_player_id: 1,
          vice_captain_player_id: 2,
        },
        linked_team_lineup: {
          formation: "4-4-2",
          players: [{ player_id: 2, name: "Linked team player", position: "FORWARD", club: "Example", projected_points: 4, now_cost: 55 }],
          projected_points: 4,
          captain_player_id: 2,
          vice_captain_player_id: 3,
          source_gameweek: 1,
        },
      });
    }
    return Promise.reject(new Error(`Unexpected request: ${path}`));
  });

  render(<FplOptimizerPage />);
  expect(await screen.findByText("Full squad player")).toBeInTheDocument();
  expect(screen.getByText("Linked team player")).toBeInTheDocument();
  expect(screen.getByText("Best XI from linked team · 4-4-2")).toBeInTheDocument();
});
