import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Panel, StatCard } from "../../components/DashboardCards";
import { api } from "../../services/api";
import { GameweekPicker } from "./GameweekPicker";
import { useFplGameweeks } from "./useFplGameweeks";

function managerErrorIsUnlinked(message) {
  return message === "FPL manager link not found";
}

export function FplPage() {
  const { gameweeks, selectedGameweek, setSelectedGameweek, loading: gameweeksLoading, error: gameweeksError } = useFplGameweeks();
  const [manager, setManager] = useState(null);
  const [history, setHistory] = useState([]);
  const [picks, setPicks] = useState(null);
  const [managerId, setManagerId] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [refreshNumber, setRefreshNumber] = useState(0);
  const [error, setError] = useState("");
  const [historyError, setHistoryError] = useState("");
  const [picksError, setPicksError] = useState("");

  useEffect(() => {
    let active = true;
    if (gameweeksLoading) {
      return () => {
        active = false;
      };
    }

    async function loadManagerData() {
      setLoading(true);
      setError("");
      setHistoryError("");
      setPicksError("");
      try {
        const linkedManager = await api.get("/fpl/manager");
        if (!active) return;
        setManager(linkedManager);
        const historyRequest = api.get("/fpl/manager/history");
        const picksRequest = selectedGameweek
          ? api.get(`/fpl/manager/picks?gameweek=${selectedGameweek}`)
          : Promise.resolve(null);
        const [historyResult, picksResult] = await Promise.allSettled([historyRequest, picksRequest]);
        if (!active) return;
        if (historyResult.status === "fulfilled") {
          setHistory(historyResult.value.current || []);
        } else {
          setHistoryError(historyResult.reason.message);
        }
        if (picksResult.status === "fulfilled") {
          setPicks(picksResult.value);
        } else {
          setPicks(null);
          setPicksError(picksResult.reason.message);
        }
      } catch (requestError) {
        if (!active) return;
        setManager(null);
        setHistory([]);
        setPicks(null);
        if (!managerErrorIsUnlinked(requestError.message)) setError(requestError.message);
      } finally {
        if (active) setLoading(false);
      }
    }
    loadManagerData();
    return () => {
      active = false;
    };
  }, [gameweeksLoading, selectedGameweek, refreshNumber]);

  const linkManager = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await api.post("/fpl/manager", { fpl_manager_id: Number(managerId) });
      setManagerId("");
      setRefreshNumber((current) => current + 1);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  };

  const unlinkManager = async () => {
    setSaving(true);
    setError("");
    try {
      await api.delete("/fpl/manager");
      setManager(null);
      setRefreshNumber((current) => current + 1);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  };

  const selectedHistory = history
    .slice()
    .sort((left, right) => right.event - left.event)
    .slice(0, 8);

  return (
    <>
      <div className="page-heading">
        <div><p className="eyebrow">Fantasy Premier League</p><h1>My Team</h1></div>
        <GameweekPicker gameweeks={gameweeks} value={selectedGameweek} onChange={setSelectedGameweek} />
      </div>
      {gameweeksLoading && <div className="loading-state">Loading FPL gameweeks...</div>}
      {gameweeksError && <div className="error-state" role="alert">{gameweeksError}</div>}
      {!gameweeksLoading && !gameweeks.length && !gameweeksError && (
        <div className="empty-state">FPL gameweeks are not available yet. Synchronize FPL data and refresh this page.</div>
      )}
      {loading && <div className="loading-state">Loading manager data...</div>}
      {!loading && !manager && (
        <Panel title="Link your FPL manager">
          <form className="inline-form fpl-manager-form" onSubmit={linkManager}>
            <input
              aria-label="FPL manager ID"
              type="number"
              min="1"
              required
              value={managerId}
              onChange={(event) => setManagerId(event.target.value)}
              placeholder="Enter your public FPL manager ID"
            />
            <button className="button primary" type="submit" disabled={saving}>
              {saving ? "Looking up..." : "Look up and link"}
            </button>
          </form>
          <small className="helper">Your manager ID is checked against your public FPL profile. Your FPL password is never requested.</small>
        </Panel>
      )}
      {error && <div className="error-state" role="alert">{error}</div>}
      {manager && (
        <>
          <div className="page-heading fpl-manager-heading">
            <div>
              <p className="eyebrow">Linked FPL team</p>
              <h2>{manager.team_name || `Manager ${manager.fpl_manager_id}`}</h2>
            </div>
            <div className="fpl-manager-actions">
              <a
                className="button primary"
                href={`https://fantasy.premierleague.com/entry/${manager.fpl_manager_id}/event/${selectedGameweek || manager.current_gameweek || 1}`}
                target="_blank"
                rel="noreferrer"
              >
                Open official FPL
              </a>
              <button className="button ghost" type="button" disabled={saving} onClick={unlinkManager}>Unlink</button>
            </div>
          </div>
          <div className="stats-grid">
            <StatCard label="Gameweek points" value={picks?.entry_history?.points ?? "—"} detail={selectedGameweek ? `Gameweek ${selectedGameweek}` : "No gameweek selected"} />
            <StatCard label="Overall points" value={manager.overall_points ?? "—"} />
            <StatCard label="Overall rank" value={manager.overall_rank?.toLocaleString() ?? "—"} />
            <StatCard label="Team value" value={`${(manager.team_value / 10).toFixed(1)}m`} detail={`${(manager.bank / 10).toFixed(1)}m in the bank`} />
          </div>
          <div className="dashboard-grid">
            <Panel title={`Team picks${selectedGameweek ? ` · GW ${selectedGameweek}` : ""}`} className="wide">
              {picksError ? <div className="empty-state">{picksError}</div> : picks?.picks?.length ? (
                <div className="fpl-pick-grid">
                  {picks.picks.map((pick) => (
                    <article className={`fpl-pick-card ${pick.position <= 11 ? "starting" : "bench"}`} key={pick.element}>
                      {pick.player?.photo_url ? <img src={pick.player.photo_url} alt="" /> : <span className="fpl-pick-placeholder">{pick.player?.name?.slice(0, 1) || "?"}</span>}
                      <div>
                        <strong>{pick.player?.name || `Player ${pick.element}`}</strong>
                        <small>{pick.player?.club || "Club unavailable"} · {pick.player?.position || "Position unavailable"}</small>
                        <small>{pick.is_captain ? "Captain" : pick.is_vice_captain ? "Vice-captain" : pick.position <= 11 ? "Starter" : `Bench ${pick.position - 11}`}</small>
                      </div>
                      {pick.player?.club_logo && <img className="fpl-pick-crest" src={pick.player.club_logo} alt="" />}
                    </article>
                  ))}
                </div>
              ) : (
                <div className="empty-state">No team picks are available for this gameweek yet.</div>
              )}
            </Panel>
            <Panel title="Recent gameweeks">
              {historyError ? <div className="empty-state">{historyError}</div> : selectedHistory.length ? (
                <div className="standings-table-wrap">
                  <table className="admin-table">
                    <thead><tr><th>GW</th><th>Points</th><th>Total</th><th>Rank</th></tr></thead>
                    <tbody>
                      {selectedHistory.map((week) => (
                        <tr key={week.event}>
                          <td>{week.event}</td><td>{week.points}</td><td>{week.total_points}</td><td>{week.overall_rank?.toLocaleString() ?? "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : <div className="empty-state">No gameweek history is available.</div>}
            </Panel>
            <Panel title="Planning tools">
              <div className="fpl-tool-links">
                <Link className="button ghost" to="/fpl/optimizer">Optimize squad and lineup</Link>
                <Link className="button ghost" to="/fpl/scout">View scout picks</Link>
              </div>
              <small className="helper">Recommendations are estimates and never change your official FPL team.</small>
            </Panel>
          </div>
        </>
      )}
    </>
  );
}
