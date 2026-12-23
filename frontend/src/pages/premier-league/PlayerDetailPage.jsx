import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../../services/api";
import { EmptyState, ErrorState, LoadingState } from "../../components/DataState";
import { ClubCrest } from "../../components/ClubCrest";
import { PlayerAvatar } from "../../components/PlayerAvatar";

export function PlayerDetailPage() {
  const { playerId } = useParams();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  useEffect(() => {
    api.get(`/premier-league/players/${playerId}`)
      .then(setData)
      .catch((reason) => setError(reason.message))
      .finally(() => setLoading(false));
  }, [playerId]);

  if (loading) return <LoadingState />;
  if (error) return <ErrorState message={error} />;
  const player = data.player;
  const fpl = data.fpl;
  return (
    <div>
      <div className="page-heading profile-heading"><div><p className="eyebrow">Player profile</p><h1>{player.full_name}</h1></div><PlayerAvatar name={player.full_name} photoUrl={player.photo_url} className="profile-player-avatar" /></div>
      <div className="detail-grid">
        <section className="panel"><header className="panel-header"><h2>Player information</h2></header><dl className="info-list">
          <div><dt>Club</dt><dd>{player.club ? <Link className="text-link player-club-link" to={`/clubs/${player.club.id}`}><ClubCrest club={player.club} className="player-club-crest" badgeClassName="club-badge player-club-badge" />{player.club.name}</Link> : "Unavailable"}</dd></div>
          <div><dt>Position</dt><dd>{player.position}</dd></div>
          <div><dt>Nationality</dt><dd>{player.nationality || "Unavailable"}</dd></div>
          <div><dt>Shirt number</dt><dd>{player.shirt_number ?? "Unavailable"}</dd></div>
          <div><dt>Status</dt><dd>{player.is_active ? "Active" : "Unavailable or inactive"}</dd></div>
        </dl></section>
        <section className="panel"><header className="panel-header"><h2>FPL record</h2></header>
          {fpl ? <dl className="info-list"><div><dt>Price</dt><dd>{(fpl.now_cost / 10).toFixed(1)}m</dd></div><div><dt>Total points</dt><dd>{fpl.total_points}</dd></div><div><dt>Event points</dt><dd>{fpl.event_points}</dd></div><div><dt>Points per game</dt><dd>{fpl.points_per_game ?? "Unavailable"}</dd></div><div><dt>Selected by</dt><dd>{fpl.selected_by_percent !== null ? `${fpl.selected_by_percent}%` : "Unavailable"}</dd></div><div><dt>Form</dt><dd>{fpl.form ?? "Unavailable"}</dd></div></dl> : <EmptyState title="No FPL record">An FPL record is not stored for this player.</EmptyState>}
        </section>
      </div>
    </div>
  );
}
