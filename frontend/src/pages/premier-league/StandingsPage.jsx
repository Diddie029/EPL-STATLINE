import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../services/api";
import { EmptyState, ErrorState, LoadingState } from "../../components/DataState";
import { ClubCrest } from "../../components/ClubCrest";

export function StandingsPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  useEffect(() => {
    api.get("/premier-league/standings")
      .then(setData)
      .catch((reason) => setError(reason.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <div className="page-heading"><div><p className="eyebrow">{data?.season_name || "Premier League"}</p><h1>League Standings</h1></div></div>
      {loading ? <LoadingState /> : error ? <ErrorState message={error} /> : (
        data?.available ? (
          <div className="panel standings-panel">
            {data.message && <p className="standings-message">{data.message}</p>}
            <div className="standings-table-wrap">
              <table className="standings-table">
                <thead><tr><th>Pos</th><th>Club</th><th>P</th><th>W</th><th>D</th><th>L</th><th>GF</th><th>GA</th><th>GD</th><th>Pts</th></tr></thead>
                <tbody>{data.items.map((row) => (
                  <tr key={row.club.id}>
                    <td>{row.position}</td>
                    <td><Link className="standing-club" to={`/clubs/${row.club.id}`}><ClubCrest club={row.club} className="standing-crest" /><strong>{row.club.name}</strong></Link></td>
                    <td>{row.played}</td><td>{row.won}</td><td>{row.drawn}</td><td>{row.lost}</td><td>{row.goals_for}</td><td>{row.goals_against}</td><td>{row.goal_difference > 0 ? `+${row.goal_difference}` : row.goal_difference}</td><td><strong>{row.points}</strong></td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          </div>
        ) : <div className="panel"><EmptyState title="Standings are not available yet">{data?.message || "Synchronize league data to load clubs and results."}</EmptyState></div>
      )}
    </div>
  );
}
