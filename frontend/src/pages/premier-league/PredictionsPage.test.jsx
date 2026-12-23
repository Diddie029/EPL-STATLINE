import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { api } from "../../services/api";
import { PredictionsPage } from "./PredictionsPage";

const predictionResponse = {
  season_name: "2026/27",
  available: true,
  method: "Estimates use current-season goal rates.",
  message: null,
  items: [
    {
      fixture_id: 1,
      gameweek_number: 12,
      kickoff_time: "2026-12-24T15:00:00Z",
      status: "SCHEDULED",
      home_club: { id: 1, name: "Arsenal", code: "ARS", logo_url: null },
      away_club: { id: 2, name: "Brighton", code: "BHA", logo_url: null },
      prediction: {
        home_expected_goals: 1.82,
        away_expected_goals: 1.1,
        most_likely_score: { home: 1, away: 1 },
        probabilities: { home_win: 55, draw: 25, away_win: 20 },
        sample_size: { home_team_matches: 11, away_team_matches: 10, league_matches: 120 },
      },
      unavailable_reason: null,
    },
  ],
};

function renderPage() {
  return render(<MemoryRouter><PredictionsPage /></MemoryRouter>);
}

afterEach(() => vi.restoreAllMocks());

describe("PredictionsPage", () => {
  it("renders real fixture estimates and supports gameweek and club filters", async () => {
    vi.spyOn(api, "get").mockResolvedValue(predictionResponse);
    renderPage();

    expect(await screen.findByText("Arsenal")).toBeInTheDocument();
    expect(screen.getByText("1.82 - 1.1")).toBeInTheDocument();
    expect(screen.getByText("55%")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Gameweek"), { target: { value: "12" } });
    fireEvent.change(screen.getByLabelText("Search clubs"), { target: { value: "bright" } });
    expect(screen.getByText("Brighton")).toBeInTheDocument();
  });

  it("explains when insufficient results prevent a forecast", async () => {
    vi.spyOn(api, "get").mockResolvedValue({
      ...predictionResponse,
      available: false,
      message: "Predictions need more completed results.",
      items: [{
        ...predictionResponse.items[0],
        prediction: null,
        unavailable_reason: "Each team needs at least 3 completed matches this season.",
      }],
    });
    renderPage();

    expect(await screen.findByText(/Each team needs at least 3 completed matches/)).toBeInTheDocument();
  });

  it("shows loading and request errors", async () => {
    let rejectRequest;
    vi.spyOn(api, "get").mockImplementation(() => new Promise((_, reject) => { rejectRequest = reject; }));
    renderPage();
    expect(screen.getByRole("status")).toHaveTextContent("Calculating match estimates");
    rejectRequest(new Error("Service unavailable"));
    expect(await screen.findByRole("alert")).toHaveTextContent("Service unavailable");
  });
});
