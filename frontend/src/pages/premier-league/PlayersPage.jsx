import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Search } from "lucide-react";
import { api } from "../../services/api";
import { EmptyState, ErrorState, LoadingState } from "../../components/DataState";
import { ClubCrest } from "../../components/ClubCrest";
import { PlayerAvatar } from "../../components/PlayerAvatar";

export function PlayersPage() {
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [clubId, setClubId] = useState("");
  const [position, setPosition] = useState("");
  const [sort, setSort] = useState("name");
  const [clubs, setClubs] = useState([]);
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(search), 250);
    return () => clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    api.get("/premier-league/clubs?page_size=100").then((data) => setClubs(data.items || [])).catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true);
    const params = new URLSearchParams({ page_size: "100", sort });
    if (debounced) params.set("search", debounced);
    if (clubId) params.set("club_id", clubId);
    if (position) params.set("position", position);
    api.get(`/premier-league/players?${params}`)
      .then((data) => setItems(data.items || []))
      .catch((reason) => setError(reason.message))
      .finally(() => setLoading(false));
  }, [debounced, clubId, position, sort]);

  return (
    <div>
      <div className="page-heading"><div><p className="eyebrow">Premier League</p><h1>Players</h1></div></div>
      <div className="filter-bar player-filters">
        <div className="search-bar"><Search size={18} /><input aria-label="Search players" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search players" /></div>
        <label>Club<select value={clubId} onChange={(event) => setClubId(event.target.value)}><option value="">All clubs</option>{clubs.map((club) => <option key={club.id} value={club.id}>{club.name}</option>)}</select></label>
        <label>Position<select value={position} onChange={(event) => setPosition(event.target.value)}><option value="">All positions</option><option>GOALKEEPER</option><option>DEFENDER</option><option>MIDFIELDER</option><option>FORWARD</option></select></label>
        <label>Sort<select value={sort} onChange={(event) => setSort(event.target.value)}><option value="name">Name</option><option value="points">FPL points</option><option value="price">Price</option></select></label>
      </div>
      {loading ? <LoadingState /> : error ? <ErrorState message={error} /> : items.length ? (
        <div className="player-grid">
          {items.map((player) => (
            <Link className="player-card" key={player.id} to={`/players/${player.id}`}>
              <PlayerAvatar name={player.full_name} photoUrl={player.photo_url} />
              <div><strong>{player.full_name}</strong><small className="player-club-line">{player.club ? <><ClubCrest club={player.club} className="player-club-crest" badgeClassName="club-badge player-club-badge" />{player.club.name}</> : "Club unavailable"} · {player.position}</small></div>
              <dl><div><dt>Price</dt><dd>{player.now_cost !== null ? `${(player.now_cost / 10).toFixed(1)}m` : "Unavailable"}</dd></div><div><dt>FPL pts</dt><dd>{player.fpl_points ?? "Unavailable"}</dd></div></dl>
            </Link>
          ))}
        </div>
      ) : <div className="panel"><EmptyState title="No players found">Try changing your filters or synchronize player data.</EmptyState></div>}
    </div>
  );
}
