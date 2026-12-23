import "@testing-library/jest-dom/vitest";

globalThis.fetch = async (url) => {
  const path = String(url);
  if (path.includes("/premier-league/overview")) {
    return {
      ok: true,
      json: async () => ({
        season: null,
        club_count: 20,
        player_count: 686,
        upcoming_fixtures: [],
        recent_results: [],
        latest_sync: null,
        standings_available: false,
      }),
    };
  }
  if (path.includes("/premier-league/standings")) {
    return {
      ok: true,
      json: async () => ({
        available: true,
        season_name: "2026/27",
        message: null,
        items: [
          {
            position: 1,
            club: { id: 1, name: "Arsenal", code: "ARS", logo_url: "https://example.test/arsenal.png" },
            played: 1,
            won: 1,
            drawn: 0,
            lost: 0,
            goals_for: 2,
            goals_against: 1,
            goal_difference: 1,
            points: 3,
          },
        ],
      }),
    };
  }
  if (path.includes("/premier-league/fixtures") || path.includes("/premier-league/results")) {
    const finished = path.includes("/premier-league/results");
    return {
      ok: true,
      json: async () => ({
        total: 1,
        items: [
          {
            id: 1,
            kickoff_time: "2026-12-24T15:00:00Z",
            status: finished ? "FINISHED" : "SCHEDULED",
            finished,
            home_score: finished ? 2 : null,
            away_score: finished ? 1 : null,
            home_club: { id: 1, name: "Arsenal", code: "ARS", logo_url: "https://example.test/arsenal.png" },
            away_club: { id: 2, name: "Chelsea", code: "CHE", logo_url: "https://example.test/chelsea.png" },
          },
        ],
      }),
    };
  }
  if (path.includes("/premier-league/clubs")) {
    return {
      ok: true,
      json: async () => ({
        total: 1,
        items: [{ id: 1, name: "Arsenal", short_name: "Arsenal", code: "ARS", logo_url: "https://example.test/arsenal.png" }],
      }),
    };
  }
  return { ok: true, json: async () => ({ items: [], total: 0, page: 1, page_size: 20 }) };
};
