import { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshCw, Search } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ErrorState, LoadingState } from "../../components/DataState";
import { api } from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { useLocation } from "react-router-dom";

const TITLES = {
  data: "Football Data Management",
  sync: "Synchronization",
  monitoring: "System Monitoring",
  security: "Security Events",
  incidents: "Incident Management",
  settings: "Platform Settings",
  analytics: "Usage Analytics",
  developer: "Developer Tools",
  backups: "Backups",
  notifications: "Notifications",
};

function formatDate(value) {
  return value ? new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value)) : "Unavailable";
}

function DataTable({ items, onSelect, actionLabel = "Open", disabledAction, emptyText = "No records found." }) {
  if (!items?.length) return <div className="empty-state">{emptyText}</div>;
  const columns = Object.keys(items[0]);
  return (
    <div className="admin-table-wrap">
      <table className="admin-table">
        <thead><tr>{columns.map((column) => <th key={column}>{column.replaceAll("_", " ")}</th>)}{onSelect && <th>Action</th>}</tr></thead>
        <tbody>
          {items.map((item, index) => (
            <tr key={item.id ?? item.key ?? index}>
              {columns.map((column) => <td key={column}>{typeof item[column] === "object" && item[column] !== null ? JSON.stringify(item[column]) : String(item[column] ?? "—")}</td>)}
              {onSelect && <td><button className="button" type="button" disabled={disabledAction?.(item)} onClick={() => onSelect(item)}>{actionLabel}</button></td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function AdminOperationsPage() {
  const { pathname } = useLocation();
  const moduleName = pathname.split("/")[2] || "";
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [resources, setResources] = useState([]);
  const [resource, setResource] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [editRecord, setEditRecord] = useState(null);
  const [editJson, setEditJson] = useState("");
  const [schedule, setSchedule] = useState({ enabled: false, interval_minutes: 60 });
  const [resolutionNotes, setResolutionNotes] = useState({});
  const [incidentAssignees, setIncidentAssignees] = useState({});
  const [notificationDraft, setNotificationDraft] = useState({ recipient_user_id: "", title: "", body: "", severity: "INFO", link: "" });
  const [explorerPath, setExplorerPath] = useState("");
  const [explorerResult, setExplorerResult] = useState(null);
  const [explorerLoading, setExplorerLoading] = useState(false);
  const [explorerError, setExplorerError] = useState("");
  const [incidentDraft, setIncidentDraft] = useState({ title: "", description: "", severity: "WARNING", source: "admin" });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const title = TITLES[moduleName] || "Administration";
  const isSuperAdmin = user?.role === "SUPER_ADMIN";
  const editableFields = resources.find((entry) => entry.key === resource)?.editable_fields || [];

  const load = useCallback(async () => {
    setError("");
    if (moduleName === "data") {
      if (!resource) {
        const result = await api.get("/admin/data/resources");
        setResources(result.items || []);
        if (result.items?.length) setResource(result.items[0].key);
        setData(result);
        return;
      }
      const params = new URLSearchParams({ page: String(page), page_size: "25" });
      if (search.trim()) params.set("search", search.trim());
      const [records, quality] = await Promise.all([
        api.get(`/admin/data/${resource}?${params}`),
        api.get("/admin/data/quality"),
      ]);
      setData({ ...records, quality });
    } else if (moduleName === "sync") {
      const [history, scheduler] = await Promise.all([
        api.get("/admin/sync/history?page_size=50"),
        api.get("/admin/sync/scheduler"),
      ]);
      setData({ ...history, scheduler });
      setSchedule({ enabled: scheduler.enabled, interval_minutes: scheduler.interval_minutes });
    } else if (moduleName === "monitoring") {
      const [health, providers, requests] = await Promise.all([
        api.get("/admin/system/health"),
        api.get("/admin/system/providers"),
        api.get("/admin/requests?page_size=25"),
      ]);
      setData({ health, providers: providers.items, requests: requests.items });
    } else if (moduleName === "settings") {
      const [settings, flags] = await Promise.all([api.get("/admin/settings"), api.get("/admin/feature-flags")]);
      setData({ settings: settings.items, flags: flags.items });
    } else if (moduleName === "security") {
      setData(await api.get("/admin/security/events?page_size=50"));
    } else if (moduleName === "incidents") {
      setData(await api.get("/admin/incidents?page_size=50"));
    } else if (moduleName === "notifications") {
      setData(await api.get("/notifications?page_size=50"));
    } else if (moduleName === "analytics") {
      setData(await api.get("/admin/analytics/summary"));
    } else if (moduleName === "developer") {
      const [tables, spec] = await Promise.all([
        api.get("/admin/developer/database/tables"),
        api.get("/admin/developer/openapi"),
      ]);
      setData({ tables: tables.items, pathCount: Object.keys(spec.paths || {}).length, paths: spec.paths || {} });
    } else if (moduleName === "backups") {
      setData(await api.get("/admin/backups"));
    } else {
      setData(null);
    }
  }, [moduleName, page, resource, search]);

  useEffect(() => {
    setLoading(true);
    load()
      .catch((reason) => setError(reason.message))
      .finally(() => setLoading(false));
  }, [load, reloadKey]);

  async function perform(action, message) {
    setError("");
    setNotice("");
    try {
      const result = await action();
      setNotice(message || (result?.status ? `Completed with status ${result.status}.` : "Changes saved."));
      setReloadKey((key) => key + 1);
    } catch (reason) {
      setError(reason.message);
    }
  }

  async function saveRecord() {
    try {
      const values = JSON.parse(editJson);
      await perform(
        () => api.patch(`/admin/data/${resource}/${editRecord.id}`, { values, reason: "Updated from Admin Control Centre" }),
        "Football data record updated.",
      );
      setEditRecord(null);
    } catch (reason) {
      setError(reason instanceof SyntaxError ? "Edit values must be valid JSON." : reason.message);
    }
  }

  const developerPaths = useMemo(() => {
    if (moduleName !== "developer" || !data?.paths) return [];
    return Object.entries(data.paths)
      .filter(([path, methods]) => methods.get && !path.includes("{"))
      .map(([path]) => path.replace(/^\/api\/v1/, ""));
  }, [data, moduleName]);

  async function runExplorerRequest() {
    if (!developerPaths.includes(explorerPath)) {
      setExplorerError("Choose an available GET endpoint from the generated API specification.");
      return;
    }
    setExplorerLoading(true);
    setExplorerError("");
    setExplorerResult(null);
    try {
      setExplorerResult(await api.get(explorerPath));
    } catch (reason) {
      setExplorerError(reason.message);
    } finally {
      setExplorerLoading(false);
    }
  }

  return (
    <div>
      <div className="page-heading">
        <div><p className="eyebrow">Admin Control Centre</p><h1>{title}</h1></div>
        <button className="button" type="button" onClick={() => setReloadKey((key) => key + 1)} disabled={loading}>
          <RefreshCw size={15} /> Refresh
        </button>
      </div>
      {error && <ErrorState message={error} />}
      {notice && <p className="admin-notice">{notice}</p>}
      {loading ? <LoadingState label={`Loading ${title.toLowerCase()}...`} /> : (
        <>
          {moduleName === "data" && (
            <>
              {data?.quality && <section className="panel"><h2>Data quality checks</h2><DataTable items={Object.entries(data.quality).filter(([, value]) => typeof value === "number").map(([key, value]) => ({ check: key.replaceAll("_", " "), count: value }))} /></section>}
              <section className="panel">
                <div className="admin-toolbar">
                  <label>Resource <select value={resource} onChange={(event) => { setResource(event.target.value); setPage(1); setEditRecord(null); }} aria-label="Select data resource">{resources.map((item) => <option key={item.key} value={item.key}>{item.key}</option>)}</select></label>
                  <label className="search-bar"><Search size={16} /><input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} placeholder="Search records" aria-label="Search data records" /></label>
                  <span>{data?.total ?? 0} records · page {page}</span>
                  <button className="button" type="button" onClick={() => perform(() => api.download(`/admin/data/${resource}/export`, `${resource}.csv`), "CSV export downloaded.")}>Export CSV</button>
                </div>
                {editRecord && (
                  <div className="admin-edit-panel">
                    <h2>Edit record {editRecord.id}</h2>
                    <p>Only server-allowlisted fields can be changed. Related records cannot be deleted here.</p>
                    <textarea aria-label="Record values JSON" rows={8} value={editJson} onChange={(event) => setEditJson(event.target.value)} />
                    <div className="admin-toolbar">
                      <button className="button primary" type="button" onClick={saveRecord}>Save record</button>
                      <button className="button" type="button" onClick={() => setEditRecord(null)}>Cancel</button>
                    </div>
                  </div>
                )}
                <DataTable
                  items={data?.items || []}
                  actionLabel="Edit"
                  onSelect={editableFields.length ? (item) => {
                    setEditRecord(item);
                    setEditJson(JSON.stringify(Object.fromEntries(editableFields.map((key) => [key, item[key] ?? null])), null, 2));
                  } : undefined}
                  emptyText="No records are available for this resource."
                />
                <div className="audit-pagination">
                  <span>{data?.total ?? 0} records</span>
                  <div>
                    <button className="button" type="button" disabled={page <= 1} onClick={() => setPage((value) => value - 1)}>Previous</button>
                    <button className="button" type="button" disabled={page * 25 >= (data?.total ?? 0)} onClick={() => setPage((value) => value + 1)}>Next</button>
                  </div>
                </div>
              </section>
            </>
          )}

          {moduleName === "sync" && (
            <>
              <section className="panel">
                <h2>Scheduler</h2>
                <p>Status: <strong>{data?.scheduler?.status || "Unavailable"}</strong> · {data?.scheduler?.process_local ? "Runs in this application process only" : ""}</p>
                <div className="admin-toolbar">
                  <label><input type="checkbox" checked={schedule.enabled} onChange={(event) => setSchedule((value) => ({ ...value, enabled: event.target.checked }))} /> Scheduler enabled</label>
                  <label>Interval (minutes) <input type="number" min="15" max="1440" value={schedule.interval_minutes} onChange={(event) => setSchedule((value) => ({ ...value, interval_minutes: Number(event.target.value) }))} /></label>
                  <button className="button primary" type="button" onClick={() => perform(() => api.patch("/admin/sync/scheduler", schedule), "Scheduler settings saved.")}>Save scheduler</button>
                </div>
                <div className="admin-toolbar">{["full", "clubs", "players", "fixtures", "gameweeks", "fpl", "managers"].map((kind) => <button key={kind} className="button" type="button" onClick={() => perform(() => api.post(`/admin/sync/${kind}`, {}), `${kind} synchronization submitted.`)}>Sync {kind}</button>)}</div>
              </section>
              <section className="panel"><h2>Synchronization history</h2><DataTable items={(data?.items || []).map((item) => ({ ...item, started_at: formatDate(item.started_at), initiated_by_user_id: item.initiated_by_user_id ?? "Scheduler" }))} actionLabel="Retry" disabledAction={(item) => item.status === "SUCCESS"} onSelect={(item) => perform(() => api.post(`/admin/sync/history/${item.id}/retry`, {}), "Retry completed.")} emptyText="No synchronization runs have been recorded." /><p className="muted">Only failed or partial runs can be retried.</p></section>
            </>
          )}

          {moduleName === "monitoring" && (
            <>
              <section className="panel"><h2>System health</h2><pre className="audit-change-details">{JSON.stringify(data?.health, null, 2)}</pre></section>
              <section className="panel"><h2>Provider availability</h2><DataTable items={data?.providers || []} /></section>
              <section className="panel"><div className="page-heading"><h2>Recent request logs</h2><button className="button" type="button" onClick={() => perform(() => api.download("/admin/requests/export", "request-logs.csv"), "Request log export downloaded.")}>Export CSV</button></div><DataTable items={(data?.requests || []).map((item) => ({ ...item, created_at: formatDate(item.created_at) }))} /></section>
            </>
          )}

          {moduleName === "settings" && (
            <>
              <section className="panel"><h2>Platform settings</h2><DataTable items={data?.settings || []} /><p>General settings can only be changed by a SUPER_ADMIN account.</p>{isSuperAdmin && data?.settings?.map((item) => typeof item.value === "boolean" && <label className="admin-setting-toggle" key={item.key}><input type="checkbox" checked={item.value} onChange={(event) => perform(() => api.patch("/admin/settings", { [item.key]: event.target.checked }), `${item.key} updated.`)} /> {item.description}</label>)}</section>
              <section className="panel"><h2>Feature flags</h2>{(data?.flags || []).map((flag) => <label className="admin-setting-toggle" key={flag.key}><input type="checkbox" checked={flag.enabled} onChange={(event) => perform(() => api.patch(`/admin/feature-flags/${flag.key}`, { enabled: event.target.checked }), `${flag.key} updated.`)} /> {flag.description}</label>)}</section>
            </>
          )}

          {moduleName === "security" && <section className="panel"><h2>Recent authentication and security events</h2><DataTable items={(data?.items || []).map((item) => ({ ...item, created_at: formatDate(item.created_at) }))} emptyText="No security events have been recorded." /></section>}

          {moduleName === "incidents" && <section className="panel">
            <h2>Create incident</h2>
            <div className="admin-incident-form">
              <input aria-label="Incident title" placeholder="Title" value={incidentDraft.title} onChange={(event) => setIncidentDraft((value) => ({ ...value, title: event.target.value }))} />
              <input aria-label="Incident source" placeholder="Source" value={incidentDraft.source} onChange={(event) => setIncidentDraft((value) => ({ ...value, source: event.target.value }))} />
              <select aria-label="Incident severity" value={incidentDraft.severity} onChange={(event) => setIncidentDraft((value) => ({ ...value, severity: event.target.value }))}><option>INFO</option><option>WARNING</option><option>ERROR</option><option>CRITICAL</option></select>
              <textarea aria-label="Incident description" placeholder="Description" value={incidentDraft.description} onChange={(event) => setIncidentDraft((value) => ({ ...value, description: event.target.value }))} />
              <button className="button primary" type="button" disabled={!incidentDraft.title.trim() || !incidentDraft.description.trim()} onClick={() => perform(() => api.post("/admin/incidents", incidentDraft), "Incident created.")}>Create incident</button>
            </div>
            <h2>Incident queue</h2><DataTable items={(data?.items || []).map((item) => ({ ...item, created_at: formatDate(item.created_at) }))} actionLabel="Advance status" onSelect={(item) => {
            const nextStatus = item.status === "OPEN" ? "ACKNOWLEDGED" : "RESOLVED";
            const resolution_notes = nextStatus === "RESOLVED" ? (resolutionNotes[item.id] || "") : item.resolution_notes;
            if (nextStatus === "RESOLVED" && !resolution_notes.trim()) {
              setError("Enter resolution notes before resolving the incident.");
              return;
            }
            perform(() => api.patch(`/admin/incidents/${item.id}`, { status: nextStatus, resolution_notes }), `Incident ${item.id} marked ${nextStatus.toLowerCase()}.`);
          }} disabledAction={(item) => item.status === "RESOLVED"} emptyText="There are no incidents." />
            {data?.items?.map((item) => <div className="admin-toolbar" key={`incident-${item.id}`}>
              <label>Assignee ID for #{item.id}<input type="number" min="1" value={incidentAssignees[item.id] ?? item.assigned_to_user_id ?? ""} onChange={(event) => setIncidentAssignees((value) => ({ ...value, [item.id]: event.target.value }))} /></label>
              <button className="button" type="button" disabled={!incidentAssignees[item.id]} onClick={() => perform(() => api.patch(`/admin/incidents/${item.id}`, { status: item.status, assigned_to_user_id: Number(incidentAssignees[item.id]) }), `Incident ${item.id} assigned.`)}>Assign</button>
              {item.status !== "RESOLVED" && <label>Resolution notes<input value={resolutionNotes[item.id] || ""} onChange={(event) => setResolutionNotes((value) => ({ ...value, [item.id]: event.target.value }))} placeholder={`Required to resolve #${item.id}`} /></label>}
            </div>)}
          </section>}

          {moduleName === "notifications" && <section className="panel">
            <h2>Send in-app notification</h2>
            <div className="admin-incident-form">
              <input aria-label="Notification title" placeholder="Title" value={notificationDraft.title} onChange={(event) => setNotificationDraft((value) => ({ ...value, title: event.target.value }))} />
              <input aria-label="Recipient user ID" type="number" min="1" placeholder="All active users (or enter user ID)" value={notificationDraft.recipient_user_id} onChange={(event) => setNotificationDraft((value) => ({ ...value, recipient_user_id: event.target.value }))} />
              <select aria-label="Notification severity" value={notificationDraft.severity} onChange={(event) => setNotificationDraft((value) => ({ ...value, severity: event.target.value }))}><option>INFO</option><option>WARNING</option><option>ERROR</option><option>CRITICAL</option></select>
              <input aria-label="Notification link" placeholder="Optional local path, e.g. /admin/incidents" value={notificationDraft.link} onChange={(event) => setNotificationDraft((value) => ({ ...value, link: event.target.value }))} />
              <textarea aria-label="Notification message" placeholder="Message" value={notificationDraft.body} onChange={(event) => setNotificationDraft((value) => ({ ...value, body: event.target.value }))} />
              <button className="button primary" type="button" disabled={!notificationDraft.title.trim() || !notificationDraft.body.trim()} onClick={() => perform(() => api.post("/admin/notifications", { ...notificationDraft, recipient_user_id: notificationDraft.recipient_user_id ? Number(notificationDraft.recipient_user_id) : null, link: notificationDraft.link || null }), "Notification sent.")}>Send notification</button>
            </div>
            <h2>Your notifications</h2><DataTable items={(data?.items || []).map((item) => ({ ...item, created_at: formatDate(item.created_at), read: Boolean(item.read_at) }))} actionLabel="Mark read" disabledAction={(item) => item.read} onSelect={(item) => perform(() => api.patch(`/notifications/${item.id}/read`, {}), "Notification marked as read.")} emptyText="You have no notifications." />
          </section>}

          {moduleName === "analytics" && <><section className="panel"><div className="page-heading"><h2>Daily page views and active users</h2><button className="button" type="button" onClick={() => perform(() => api.download("/admin/analytics/export", "platform-usage.csv"), "Usage export downloaded.")}>Export CSV</button></div>{data?.daily?.length ? <div className="admin-chart"><ResponsiveContainer width="100%" height={280}><LineChart data={data.daily}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="date" /><YAxis /><Tooltip /><Line type="monotone" dataKey="page_views" stroke="#38bdf8" /><Line type="monotone" dataKey="active_users" stroke="#34d399" /></LineChart></ResponsiveContainer></div> : <div className="empty-state">No usage events were collected in this range.</div>}</section><section className="panel"><h2>Usage by section</h2>{data?.sections?.length ? <div className="admin-chart"><ResponsiveContainer width="100%" height={260}><BarChart data={data.sections}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="section" /><YAxis /><Tooltip /><Bar dataKey="views" fill="#38bdf8" /></BarChart></ResponsiveContainer></div> : <div className="empty-state">No section usage is available.</div>}<p className="muted">Only collected events are shown; unavailable measures are not estimated.</p></section></>}

          {moduleName === "developer" && <><section className="panel"><h2>Read-only database inspector</h2><DataTable items={data?.tables || []} /></section><section className="panel"><h2>API explorer</h2><p>{data?.pathCount ?? 0} API paths are available in the generated OpenAPI specification. The request runner is limited to listed GET endpoints.</p><div className="admin-toolbar"><label>GET endpoint<select aria-label="API explorer endpoint" value={explorerPath} onChange={(event) => setExplorerPath(event.target.value)}><option value="">Select an endpoint</option>{developerPaths.map((path) => <option key={path} value={path}>{path}</option>)}</select></label><button className="button primary" type="button" disabled={!explorerPath || explorerLoading} onClick={runExplorerRequest}>{explorerLoading ? "Running..." : "Run GET"}</button></div>{explorerError && <ErrorState message={explorerError} />}{explorerResult !== null && <pre className="audit-change-details">{JSON.stringify(explorerResult, null, 2)}</pre>}<pre className="audit-change-details">{developerPaths.join("\n")}</pre></section></>}

          {moduleName === "backups" && <section className="panel"><h2>Backup integration status</h2><pre className="audit-change-details">{JSON.stringify(data?.capability, null, 2)}</pre><p className="muted">Backup creation and restore remain disabled; no successful backup is implied by this status page.</p><DataTable items={data?.items || []} emptyText="No backup runs are recorded." /></section>}
        </>
      )}
    </div>
  );
}
