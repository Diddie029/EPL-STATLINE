import { useEffect, useState } from "react";
import { Panel } from "../../components/DashboardCards";
import { api } from "../../services/api";
import { GameweekPicker } from "./GameweekPicker";
import { useFplGameweeks } from "./useFplGameweeks";

function PlayerRows({ players, captainId, viceCaptainId }) {
  return (
    <div className="fpl-player-list">
      {players.map((player) => (
        <article className="fpl-player-row" key={player.player_id}>
          {player.photo_url ? <img src={player.photo_url} alt="" /> : <span className="fpl-pick-placeholder">{player.name.slice(0, 1)}</span>}
          <div className="fpl-player-info">
            <strong>{player.name}</strong>
            <small>{player.position} · {player.club}</small>
          </div>
          <div className="fpl-player-points">
            <strong>{player.projected_points} pts</strong>
            <small>{player.now_cost / 10}m{player.player_id === captainId ? " · Captain" : player.player_id === viceCaptainId ? " · Vice" : ""}</small>
          </div>
        </article>
      ))}
    </div>
  );
}

export function FplOptimizerPage() {
  const { gameweeks, selectedGameweek, setSelectedGameweek, loading: gameweeksLoading, error: gameweeksError } = useFplGameweeks();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    if (!selectedGameweek) return undefined;
    setLoading(true);
    setError("");
    api.get(`/fpl/optimizer?gameweek=${selectedGameweek}`)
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
        <div><p className="eyebrow">Fantasy Premier League</p><h1>Team Optimizer</h1></div>
        <GameweekPicker gameweeks={gameweeks} value={selectedGameweek} onChange={setSelectedGameweek} />
      </div>
      {gameweeksLoading && <div className="loading-state">Loading gameweeks...</div>}
      {gameweeksError && <div className="error-state" role="alert">{gameweeksError}</div>}
      {loading && <div className="loading-state">Optimizing your team...</div>}
      {error && <div className="error-state" role="alert">{error}</div>}
      {data && (
        <>
          <div className="fpl-explanation">
            <strong>Gameweek {data.gameweek} recommendations</strong>
            <span>{data.explanation}</span>
          </div>
          <div className="fpl-optimizer-grid">
            <Panel title={`Recommended 15-player squad · ${(data.optimal_squad.total_cost / 10).toFixed(1)}m / ${(data.optimal_squad.budget / 10).toFixed(1)}m`}>
              <PlayerRows
                players={data.optimal_squad.players}
                captainId={data.optimal_squad.captain_player_id}
                viceCaptainId={data.optimal_squad.vice_captain_player_id}
              />
              <div className="fpl-total-points">Estimated total: {data.optimal_squad.projected_points} points</div>
            </Panel>
            <Panel title={data.linked_team_lineup ? `Best XI from linked team · ${data.linked_team_lineup.formation}` : "Best XI from linked team"}>
              {data.linked_team_lineup ? (
                <>
                  <PlayerRows
                    players={data.linked_team_lineup.players}
                    captainId={data.linked_team_lineup.captain_player_id}
                    viceCaptainId={data.linked_team_lineup.vice_captain_player_id}
                  />
                  <div className="fpl-total-points">
                    Estimated total: {data.linked_team_lineup.projected_points} points
                    {data.linked_team_lineup.source_gameweek ? ` · Based on GW ${data.linked_team_lineup.source_gameweek} picks` : ""}
                  </div>
                </>
              ) : (
                <div className="empty-state">Link your FPL manager to optimize its submitted squad. The full-squad recommendation is available above.</div>
              )}
            </Panel>
          </div>
        </>
      )}
      {!gameweeksLoading && !gameweeks.length && !gameweeksError && (
        <div className="empty-state">No FPL gameweeks are synchronized yet.</div>
      )}
    </>
  );
}
