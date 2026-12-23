import { useCallback, useEffect, useState } from "react";
import { Activity, RefreshCw, ShieldCheck, Users } from "lucide-react";
import { Link } from "react-router-dom";
import { Panel, StatCard } from "../../components/DashboardCards";
import { ErrorState, LoadingState } from "../../components/DataState";
import { api } from "../../services/api";

function formatDate(value) {
  return value ? new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value)) : "Not available";
}

export function AdminPage() {
  const [overview, setOverview] = useState(null);
  const [health, setHealth] = useState(null);
  const [syncs, setSyncs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setError("");
    const [overviewResult, healthResult, syncResult] = await Promise.all([
      api.get("/admin/overview"),
      api.get("/admin/system/health"),
      api.get("/admin/sync/history?page_size=5"),
    ]);
    setOverview(overviewResult);
    setHealth(healthResult);
    setSyncs(syncResult.items || []);
  }, []);

  useEffect(() => {
    load()
      .catch((reason) => setError(reason.message))
      .finally(() => setLoading(false));
  }, [load]);

  async function runSync() {
    setSyncing(true);
    setNotice("");
    setError("");
    try {
      const result = await api.post("/admin/sync/full", {});
      const failed = (result.logs || []).filter((item) => item.status === "FAILED");
      setNotice(failed.length ? `${failed.length} synchronization task(s) failed. See the latest sync records below.` : "Data synchronization completed.");
      await load();
    } catch (reason) {
      setError(reason.message);
    } finally {
      setSyncing(false);
    }
  }

  if (loading) return <LoadingState label="Loading administration overview..." />;
  if (error && !overview) return <ErrorState message={error} />;

  return (
    <div>
      <div className="page-heading">
        <div><p className="eyebrow">Administration</p><h1>System Overview</h1></div>
        <button className="button primary" type="button" disabled={syncing} onClick={runSync}>
          <RefreshCw size={15} /> {syncing ? "Synchronizing..." : "Sync data now"}
        </button>
      </div>
      {error && <ErrorState message={error} />}
      {notice && <p className="admin-notice">{notice}</p>}
      <div className="stats-grid">
        <StatCard label="Registered users" value={overview?.total_users ?? 0} detail="Accounts in the system" icon={Users} />
        <StatCard label="Active users" value={overview?.active_users ?? 0} detail="Accounts able to sign in" icon={ShieldCheck} />
        <StatCard label="System health" value={health?.application?.status || "Unavailable"} detail={`Database: ${health?.database?.status || "unknown"} · Scheduler: ${health?.scheduler?.status || "unknown"}`} icon={Activity} accent={health?.database?.status === "healthy" ? "#12b886" : "#ff7777"} />
        <StatCard label="Clubs / players" value={`${overview?.club_count ?? 0} / ${overview?.player_count ?? 0}`} detail={`${overview?.fixture_count ?? 0} fixtures · ${overview?.season_count ?? 0} seasons`} icon={Users} />
      </div>
      <div className="dashboard-grid">
        <Panel title="Data synchronization" action={<Link className="text-button" to="/admin/users">Manage users</Link>}>
          <div className="admin-summary">
            <div><span>Latest provider</span><strong>{overview?.latest_sync?.provider || "No sync recorded"}</strong></div>
            <div><span>Latest status</span><strong className={`sync-status ${overview?.latest_sync?.status === "SUCCESS" ? "success" : ""}`}>{overview?.latest_sync?.status || "Waiting for first sync"}</strong></div>
            <div><span>Last started</span><strong>{formatDate(overview?.latest_sync?.started_at)}</strong></div>
          </div>
        </Panel>
        <Panel title="Recent synchronization runs">
          {syncs.length ? (
            <div className="admin-table-wrap">
              <table className="admin-table">
                <thead><tr><th>Type</th><th>Provider</th><th>Status</th><th>Started</th></tr></thead>
                <tbody>{syncs.map((item) => <tr key={item.id}><td>{item.synchronization_type}</td><td>{item.provider}</td><td><span className={`sync-status ${item.status === "SUCCESS" ? "success" : item.status === "FAILED" ? "failed" : ""}`}>{item.status}</span></td><td>{formatDate(item.started_at)}</td></tr>)}</tbody>
              </table>
            </div>
          ) : <div className="empty-state">No synchronization has been recorded yet. Use “Sync data now” to fetch league data.</div>}
        </Panel>
      </div>
    </div>
  );
}
