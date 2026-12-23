import { CalendarDays } from "lucide-react";
import { ClubCrest } from "./ClubCrest";

function ClubLabel({ club }) {
  return (
    <span className="club-label">
      <ClubCrest club={club} className="fixture-club-crest" />
      <strong>{club.name}</strong>
    </span>
  );
}

export function FixtureCard({ fixture, showResult = false }) {
  const date = fixture.kickoff_time
    ? new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(new Date(fixture.kickoff_time))
    : "Kickoff unavailable";
  return (
    <article className="fixture-card">
      <div className="fixture-meta"><span><CalendarDays size={14} /> {date}</span><span>{fixture.status}</span></div>
      <div className="fixture-teams">
        <ClubLabel club={fixture.home_club} />
        <strong className="fixture-score">
          {showResult && fixture.home_score !== null && fixture.away_score !== null
            ? `${fixture.home_score} - ${fixture.away_score}`
            : "vs"}
        </strong>
        <ClubLabel club={fixture.away_club} />
      </div>
    </article>
  );
}
