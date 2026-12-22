import { Panel, StatCard } from "../../components/DashboardCards";

export function FplPage() {
  return (
    <>
      <div className="page-heading"><div><p className="eyebrow">Fantasy Premier League</p><h1>My Team</h1></div></div>
      <div className="stats-grid">
        <StatCard label="Gameweek points" value="Unavailable" detail="Connect your manager ID" />
        <StatCard label="Overall rank" value="—" detail="No team data loaded" />
        <StatCard label="Team value" value="Unavailable" detail="FPL integration pending" />
        <StatCard label="Money in the bank" value="—" detail="No team data loaded" />
      </div>
      <div className="dashboard-grid">
        <Panel title="Captain recommendation"><div className="empty-state">Analysis unavailable.</div></Panel>
        <Panel title="Transfer recommendations"><div className="empty-state">Analysis unavailable.</div></Panel>
        <Panel title="FPL manager ID" className="wide">
          <form className="inline-form" onSubmit={(event) => event.preventDefault()}>
            <input aria-label="FPL manager ID" placeholder="Enter FPL manager ID" />
            <button className="button primary" type="button">Save manager ID</button>
          </form>
          <small className="helper">Manager lookup will be added in a later phase.</small>
        </Panel>
      </div>
    </>
  );
}
