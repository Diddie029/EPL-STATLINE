import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../../services/api";
import { FixtureCard } from "../../components/FixtureCard";
import { EmptyState, ErrorState, LoadingState } from "../../components/DataState";
import { ClubCrest } from "../../components/ClubCrest";
import { PlayerAvatar } from "../../components/PlayerAvatar";

export function ClubDetailPage() {
  const { clubId } = useParams();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  useEffect(() => {
    api.get(`/premier-league/clubs/${clubId}`)
      .then(setData)
      .catch((reason) => setError(reason.message))
      .finally(() => setLoading(false));
  }, [clubId]);

  if (loading) return <LoadingState />;
  if (error) return <ErrorState message={error} />;
  const club = data.club;
  return (
    <div>
      <div className="page-heading">
        <div><p className="eyebrow">Club profile</p><h1>{club.name}</h1></div>
        <ClubCrest club={club} className="profile-crest" badgeClassName="club-badge large profile-crest-fallback" />
      </div>
      <div className="detail-grid">
        <section className="panel"><header className="panel-header"><h2>Club information</h2></header>
          <dl className="info-list"><div><dt>Short name</dt><dd>{club.short_name}</dd></div><div><dt>Venue</dt><dd>{club.stadium || "Unavailable"}</dd></div><div><dt>City</dt><dd>{club.city || "Unavailable"}</dd></div><div><dt>Founded</dt><dd>{club.founded_year ?? "Unavailable"}</dd></div></dl>
        </section>
        <section className="panel"><header className="panel-header"><h2>Squad</h2></header>
          {data.squad.length ? <div className="player-mini-list">{data.squad.map((player) => <Link key={player.id} to={`/players/${player.id}`}><PlayerAvatar name={player.full_name} photoUrl={player.photo_url} className="player-mini-avatar" /><span className="player-mini-name">{player.full_name}</span><small>{player.position}{player.fpl_points !== null ? ` · ${player.fpl_points} pts` : ""}</small></Link>)}</div> : <EmptyState title="No squad data">Player-club assignments have not been synchronized.</EmptyState>}
        </section>
      </div>
      <section className="panel"><header className="panel-header"><h2>Recent and upcoming fixtures</h2></header>
        {data.fixtures.length ? <div className="fixture-list">{data.fixtures.map((fixture) => <FixtureCard key={fixture.id} fixture={fixture} showResult={fixture.finished} />)}</div> : <EmptyState title="No club fixtures">No fixtures involving this club are stored.</EmptyState>}
      </section>
    </div>
  );
}
