import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Search } from "lucide-react";
import { api } from "../../services/api";
import { EmptyState, ErrorState, LoadingState } from "../../components/DataState";
import { ClubCrest } from "../../components/ClubCrest";

export function ClubsPage() {
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(search), 250);
    return () => clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    setLoading(true);
    api.get(`/premier-league/clubs?page_size=100${debounced ? `&search=${encodeURIComponent(debounced)}` : ""}`)
      .then((data) => setItems(data.items || []))
      .catch((reason) => setError(reason.message))
      .finally(() => setLoading(false));
  }, [debounced]);

  return (
    <div>
      <div className="page-heading"><div><p className="eyebrow">Premier League</p><h1>Clubs</h1></div></div>
      <div className="search-bar"><Search size={18} /><input aria-label="Search clubs" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search clubs" /></div>
      {loading ? <LoadingState /> : error ? <ErrorState message={error} /> : items.length ? (
        <div className="club-grid">
          {items.map((club) => (
            <Link className="club-card" key={club.id} to={`/clubs/${club.id}`}>
              <ClubCrest club={club} className="club-card-crest" badgeClassName="club-badge large" />
              <div><strong>{club.name}</strong><small>{club.stadium || "Venue unavailable"}</small></div>
            </Link>
          ))}
        </div>
      ) : <div className="panel"><EmptyState title="No clubs found">{debounced ? "Try a different search." : "Club records have not been synchronized."}</EmptyState></div>}
    </div>
  );
}
