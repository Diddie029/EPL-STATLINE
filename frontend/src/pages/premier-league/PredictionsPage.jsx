import { useEffect, useMemo, useState } from "react";
import { CalendarDays, Info, Sparkles } from "lucide-react";
import { api } from "../../services/api";
import { ClubCrest } from "../../components/ClubCrest";
import { EmptyState, ErrorState, LoadingState } from "../../components/DataState";

function PredictionCard({ fixture }) {
  const date = fixture.kickoff_time
    ? new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(new Date(fixture.kickoff_time))
    : "Kickoff unavailable";
  const prediction = fixture.prediction;

  return (
    <article className="prediction-card">
      <div className="fixture-meta">
        <span><CalendarDays size={14} /> {date}</span>
        <span>{fixture.gameweek_number ? `Gameweek ${fixture.gameweek_number}` : fixture.status}</span>
      </div>
      <div className="prediction-matchup">
        <div className="prediction-club">
          <ClubCrest club={fixture.home_club} className="fixture-club-crest" />
          <strong>{fixture.home_club.name}</strong>
        </div>
        <span className="prediction-vs">VS</span>
        <div className="prediction-club away">
          <ClubCrest club={fixture.away_club} className="fixture-club-crest" />
          <strong>{fixture.away_club.name}</strong>
        </div>
      </div>
      {prediction ? (
        <>
          <div className="prediction-scoreline">
            <div><small>Expected goals</small><strong>{prediction.home_expected_goals} - {prediction.away_expected_goals}</strong></div>
            <div><small>Most likely score</small><strong>{prediction.most_likely_score.home} - {prediction.most_likely_score.away}</strong></div>
          </div>
          <div className="prediction-outcomes" aria-label="Estimated match outcome probabilities">
            <div><strong>{prediction.probabilities.home_win}%</strong><span>Home win</span></div>
            <div><strong>{prediction.probabilities.draw}%</strong><span>Draw</span></div>
            <div><strong>{prediction.probabilities.away_win}%</strong><span>Away win</span></div>
          </div>
          <div className="prediction-probability-bar" aria-hidden="true">
            <span className="home" style={{ width: `${prediction.probabilities.home_win}%` }} />
            <span className="draw" style={{ width: `${prediction.probabilities.draw}%` }} />
            <span className="away" style={{ width: `${prediction.probabilities.away_win}%` }} />
          </div>
          <small className="prediction-sample">
            Based on {prediction.sample_size.home_team_matches} {fixture.home_club.name} matches,
            {" "}{prediction.sample_size.away_team_matches} {fixture.away_club.name} matches and
            {" "}{prediction.sample_size.league_matches} league results.
          </small>
        </>
      ) : (
        <p className="prediction-unavailable">{fixture.unavailable_reason || "There is not enough completed match data for an estimate yet."}</p>
      )}
    </article>
  );
}

export function PredictionsPage() {
  const [data, setData] = useState(null);
  const [gameweek, setGameweek] = useState("");
  const [teamSearch, setTeamSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    api.get("/premier-league/predictions")
      .then((response) => {
        if (active) setData(response);
      })
      .catch((reason) => {
        if (active) setError(reason.message || "Predictions could not be loaded.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, []);

  const gameweeks = useMemo(
    () => [...new Set((data?.items || []).map((item) => item.gameweek_number).filter(Boolean))].sort((a, b) => a - b),
    [data],
  );
  const items = useMemo(() => {
    const search = teamSearch.trim().toLowerCase();
    return (data?.items || []).filter((fixture) => {
      const matchesGameweek = !gameweek || String(fixture.gameweek_number) === gameweek;
      const matchesTeam = !search || `${fixture.home_club.name} ${fixture.away_club.name}`.toLowerCase().includes(search);
      return matchesGameweek && matchesTeam;
    });
  }, [data, gameweek, teamSearch]);

  return (
    <div>
      <div className="page-heading">
        <div><p className="eyebrow">Match analysis</p><h1>Predictions</h1></div>
        {data?.season_name && <span className="status-pill">{data.season_name} season</span>}
      </div>
      <div className="prediction-disclaimer">
        <Info size={17} aria-hidden="true" />
        <span>Estimates from this season's actual scores, not guarantees. They are for analysis only, not betting advice.</span>
      </div>
      <div className="filter-bar prediction-filters">
        <label>
          Gameweek
          <select value={gameweek} onChange={(event) => setGameweek(event.target.value)}>
            <option value="">All upcoming</option>
            {gameweeks.map((week) => <option key={week} value={week}>Gameweek {week}</option>)}
          </select>
        </label>
        <label>
          Search clubs
          <input value={teamSearch} onChange={(event) => setTeamSearch(event.target.value)} placeholder="e.g. Arsenal" />
        </label>
      </div>
      <div className="prediction-method panel">
        <Sparkles size={17} aria-hidden="true" />
        <span>{data?.method || "A transparent goals model uses current-season home and away scoring rates."}</span>
      </div>
      {loading ? <LoadingState label="Calculating match estimates..." /> : error ? <ErrorState message={error} /> : items.length ? (
        <div className="prediction-list">
          {items.map((fixture) => <PredictionCard key={fixture.fixture_id} fixture={fixture} />)}
        </div>
      ) : (
        <div className="panel">
          <EmptyState title={data?.items?.length ? "No matches match these filters" : "No upcoming fixtures"}>
            {data?.message || "Upcoming fixtures and estimates will appear here when current-season match data is available."}
          </EmptyState>
        </div>
      )}
    </div>
  );
}
