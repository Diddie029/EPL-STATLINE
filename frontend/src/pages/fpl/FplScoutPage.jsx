import { useEffect, useState } from "react";
import { Panel } from "../../components/DashboardCards";
import { api } from "../../services/api";
import { GameweekPicker } from "./GameweekPicker";
import { useFplGameweeks } from "./useFplGameweeks";

const positionLabels = {
  GOALKEEPER: "Goalkeepers",
  DEFENDER: "Defenders",
  MIDFIELDER: "Midfielders",
  FORWARD: "Forwards",
};

export function FplScoutPage() {
  const { gameweeks, selectedGameweek, setSelectedGameweek, loading: gameweeksLoading, error: gameweeksError } = useFplGameweeks();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    if (!selectedGameweek) return undefined;
    setLoading(true);
    setError("");
    api.get(`/fpl/scout-picks?gameweek=${selectedGameweek}`)
      .then((response) => {
        if (active) setData(response);
      })
      .catch((requestError) => {
        if (active) {
          setData(null);
          setError(requestError.message);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedGameweek]);

  return (
    <>
      <div className="page-heading">
        <div><p className="eyebrow">Fantasy Premier League</p><h1>Scout Picks</h1></div>
        <GameweekPicker gameweeks={gameweeks} value={selectedGameweek} onChange={setSelectedGameweek} />
      </div>
      {gameweeksLoading && <div className="loading-state">Loading gameweeks...</div>}
      {gameweeksError && <div className="error-state" role="alert">{gameweeksError}</div>}
      {loading && <div className="loading-state">Calculating gameweek picks...</div>}
      {error && <div className="error-state" role="alert">{error}</div>}
      {data && (
        <>
          <div className="fpl-explanation">
            <strong>Gameweek {data.gameweek} · {data.score_type === "actual" ? "Actual points" : data.score_type === "mixed" ? "Actual points and estimates" : "Estimated picks"}</strong>
            <span>{data.explanation}</span>
          </div>
          <div className="fpl-scout-grid">
            {Object.entries(data.picks).map(([position, picks]) => (
              <Panel title={positionLabels[position] || position} key={position}>
                {picks.length ? (
                  <div className="fpl-player-list">
                    {picks.map((player, index) => (
                      <article className="fpl-player-row" key={player.player_id}>
                        <span className="fpl-player-rank">{index + 1}</span>
                        {player.photo_url ? <img src={player.photo_url} alt="" /> : <span className="fpl-pick-placeholder">{player.name.slice(0, 1)}</span>}
                        <div className="fpl-player-info">
                          <strong>{player.name}</strong>
                          <small>{player.club}{player.fixtures.length ? ` · ${player.fixtures.map((fixture) => `${fixture.is_home ? "vs" : "at"} ${fixture.opponent}`).join(", ")}` : " · No fixture"}</small>
                        </div>
                        <div className="fpl-player-points">
                          <strong>{player.projected_points}</strong>
                          <small>{player.score_type === "actual" ? "pts" : "est. pts"}</small>
                        </div>
                      </article>
                    ))}
                  </div>
                ) : <div className="empty-state">No players are available for this position.</div>}
              </Panel>
            ))}
          </div>
        </>
      )}
      {!gameweeksLoading && !gameweeks.length && !gameweeksError && (
        <div className="empty-state">No FPL gameweeks are synchronized yet.</div>
      )}
    </>
  );
}
