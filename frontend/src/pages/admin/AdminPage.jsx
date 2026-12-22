import { Panel, StatCard } from "../../components/DashboardCards";

export function AdminPage() {
  return (
    <>
      <div className="page-heading"><div><p className="eyebrow">Administration</p><h1>System Overview</h1></div></div>
      <div className="stats-grid">
        <StatCard label="Registered users" value="Live" detail="From database" />
        <StatCard label="Active users" value="Live" detail="From database" />
        <StatCard label="API health" value="Online" detail="/api/v1/health" />
        <StatCard label="Data records" value="Unavailable" detail="Synchronization pending" />
      </div>
      <div className="dashboard-grid">
        <Panel title="Recent administrative activity"><div className="empty-state">No audit events recorded.</div></Panel>
        <Panel title="Last synchronization"><div className="empty-state">No synchronization has been configured.</div></Panel>
      </div>
    </>
  );
}
