import { useEffect, useState } from "react";
import { api } from "../../services/api";
import { FixtureCard } from "../../components/FixtureCard";
import { EmptyState, ErrorState, LoadingState } from "../../components/DataState";

export function FixturesPage() {
  const [view, setView] = useState("fixtures");
  const [clubId, setClubId] = useState("");
  const [clubs, setClubs] = useState([]);
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/premier-league/clubs?page_size=100").then((data) => setClubs(data.items)).catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true);
    setError("");
    const params = new URLSearchParams({ page_size: "100" });
    if (clubId) params.set("club_id", clubId);
    api.get(`/premier-league/${view}?${params}`)
      .then((data) => setItems(data.items || []))
      .catch((reason) => setError(reason.message))
      .finally(() => setLoading(false));
  }, [view, clubId]);

  return (
    <div>
      <div className="page-heading">
        <div><p className="eyebrow">Premier League</p><h1>{view === "fixtures" ? "Upcoming Fixtures" : "Recent Results"}</h1></div>
      </div>
      <div className="filter-bar">
        <div className="segmented">
          <button type="button" className={view === "fixtures" ? "active" : ""} onClick={() => setView("fixtures")}>Upcoming</button>
          <button type="button" className={view === "results" ? "active" : ""} onClick={() => setView("results")}>Results</button>
        </div>
        <label>
          Club
          <select value={clubId} onChange={(event) => setClubId(event.target.value)}>
            <option value="">All clubs</option>
            {clubs.map((club) => <option key={club.id} value={club.id}>{club.name}</option>)}
          </select>
        </label>
      </div>
      {loading ? <LoadingState /> : error ? <ErrorState message={error} /> : items.length ? (
        <div className="fixture-list">{items.map((fixture) => <FixtureCard key={fixture.id} fixture={fixture} showResult={view === "results"} />)}</div>
      ) : (
        <div className="panel"><EmptyState title={view === "fixtures" ? "No upcoming fixtures" : "No recent results"}>{view === "fixtures" ? "Upcoming match data will appear here after the first data synchronization." : "Completed match results will appear here after the first data synchronization."}</EmptyState></div>
      )}
    </div>
  );
}
