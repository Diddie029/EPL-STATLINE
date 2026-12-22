import { Activity, CalendarDays, Trophy, Users } from "lucide-react";
import { Panel, StatCard } from "../../components/DashboardCards";

export function OverviewPage() {
  return (
    <>
      <div className="page-heading">
        <div><p className="eyebrow">Premier League</p><h1>Overview</h1></div>
        <span className="status-pill"><span /> Demo workspace</span>
      </div>
      <div className="stats-grid">
        <StatCard label="Current gameweek" value="Unavailable" detail="Awaiting FPL synchronization" icon={CalendarDays} />
        <StatCard label="Live matches" value="0" detail="No live feed connected" icon={Activity} accent="#12b886" />
        <StatCard label="Top performer" value="Unavailable" detail="Data integration pending" icon={Users} />
        <StatCard label="League leader" value="Unavailable" detail="Do not display demo data as real" icon={Trophy} />
      </div>
      <div className="dashboard-grid">
        <Panel title="League standings" action={<button className="text-button">View table</button>}>
          <div className="empty-state">Standings unavailable until a verified data source is connected.</div>
        </Panel>
        <Panel title="Upcoming fixtures">
          <div className="empty-state">No fixtures loaded. Official live data is never simulated.</div>
        </Panel>
        <Panel title="Recent results" className="wide">
          <div className="empty-state">Recent match results will appear after synchronization.</div>
        </Panel>
      </div>
    </>
  );
}
