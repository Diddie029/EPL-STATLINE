import { useEffect, useState } from "react";
import { Building2, CalendarDays, RefreshCw, Trophy, Users } from "lucide-react";
import { Link } from "react-router-dom";
import { Panel, StatCard } from "../../components/DashboardCards";
import { FixtureCard } from "../../components/FixtureCard";
import { EmptyState, ErrorState, LoadingState } from "../../components/DataState";
import { api } from "../../services/api";

export function OverviewPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/premier-league/overview")
      .then(setData)
      .catch((reason) => setError(reason.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingState label="Loading Premier League overview..." />;
  if (error) return <ErrorState message={error} />;

  return (
    <>
      <div className="page-heading">
        <div>
          <p className="eyebrow">Premier League</p>
          <h1>{data?.season?.name ? `Overview · ${data.season.name}` : "Overview"}</h1>
        </div>
        <span className="status-pill"><span /> {data?.latest_sync?.status || "No sync recorded"}</span>
      </div>
      <div className="stats-grid">
        <StatCard label="Clubs" value={data?.club_count ?? 0} detail="Synchronized club records" icon={Building2} />
        <StatCard label="Players" value={data?.player_count ?? 0} detail="Synchronized player records" icon={Users} />
        <StatCard label="Upcoming fixtures" value={data?.upcoming_fixtures?.length ?? 0} detail="Available database records" icon={CalendarDays} />
        <StatCard label="Latest sync" value={data?.latest_sync?.status || "Unavailable"} detail={data?.latest_sync?.provider || "No provider run recorded"} icon={RefreshCw} accent="#12b886" />
      </div>
      <div className="dashboard-grid">
        <Panel title="League standings" action={<Link className="text-button" to="/standings">View table</Link>}>
          {data?.standings_available ? (
            <EmptyState title="Current league table">Standings are calculated from completed match results.</EmptyState>
          ) : (
            <EmptyState title="Standings are not available yet">Synchronize league data to load clubs and results.</EmptyState>
          )}
        </Panel>
        <Panel title="Upcoming fixtures" action={<Link className="text-button" to="/fixtures">View fixtures</Link>}>
          {data?.upcoming_fixtures?.length ? (
            <div className="fixture-list">{data.upcoming_fixtures.map((fixture) => <FixtureCard key={fixture.id} fixture={fixture} />)}</div>
          ) : (
            <EmptyState title="No upcoming fixtures">Fixture data has not been synchronized.</EmptyState>
          )}
        </Panel>
        <Panel title="Recent results" className="wide">
          {data?.recent_results?.length ? (
            <div className="fixture-list">{data.recent_results.map((fixture) => <FixtureCard key={fixture.id} fixture={fixture} showResult />)}</div>
          ) : (
            <EmptyState title="No recent results">Completed match data has not been synchronized.</EmptyState>
          )}
        </Panel>
      </div>
    </>
  );
}
