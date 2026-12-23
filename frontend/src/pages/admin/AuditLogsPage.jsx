import { useEffect, useState } from "react";
import { RefreshCw, Search } from "lucide-react";
import { ErrorState, LoadingState } from "../../components/DataState";
import { api } from "../../services/api";

const PAGE_SIZE = 25;

function formatDate(value) {
  return value
    ? new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value))
    : "Unavailable";
}

export function AuditLogsPage() {
  const [search, setSearch] = useState("");
  const [outcome, setOutcome] = useState("");
  const [page, setPage] = useState(1);
  const [reloadKey, setReloadKey] = useState(0);
  const [result, setResult] = useState({ items: [], total: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const params = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) });
    if (search.trim()) params.set("search", search.trim());
    if (outcome) params.set("outcome", outcome);
    setLoading(true);
    setError("");
    api.get(`/admin/audit-logs?${params}`)
      .then(setResult)
      .catch((reason) => setError(reason.message))
      .finally(() => setLoading(false));
  }, [page, search, outcome, reloadKey]);

  const pageCount = Math.max(1, Math.ceil(result.total / PAGE_SIZE));

  return (
    <div>
      <div className="page-heading">
        <div><p className="eyebrow">Administration</p><h1>Audit Log</h1></div>
        <button className="button" type="button" onClick={() => setReloadKey((key) => key + 1)} disabled={loading}>
          <RefreshCw size={15} /> Refresh
        </button>
      </div>
      <div className="audit-filters">
        <label className="search-bar">
          <Search size={18} />
          <input
            aria-label="Search audit log"
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setPage(1);
            }}
            placeholder="Search action, resource ID, or reason"
          />
        </label>
        <label>
          <span>Outcome</span>
          <select
            aria-label="Filter by outcome"
            value={outcome}
            onChange={(event) => {
              setOutcome(event.target.value);
              setPage(1);
            }}
          >
            <option value="">All outcomes</option>
            <option value="SUCCESS">Success</option>
            <option value="PARTIAL_SUCCESS">Partial success</option>
            <option value="FAILED">Failed</option>
          </select>
        </label>
      </div>
      {error && <ErrorState message={error} />}
      {loading ? <LoadingState label="Loading audit records..." /> : (
        <div className="panel admin-table-wrap">
          {result.items.length ? (
            <table className="admin-table">
              <thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Resource</th><th>Outcome</th><th>Changes</th></tr></thead>
              <tbody>
                {result.items.map((entry) => (
                  <tr key={entry.id}>
                    <td>{formatDate(entry.created_at)}</td>
                    <td>{entry.actor_user_id ?? "System"}{entry.actor_role ? ` · ${entry.actor_role}` : ""}</td>
                    <td>{entry.action}</td>
                    <td>{entry.resource_type}{entry.resource_id ? ` · ${entry.resource_id}` : ""}</td>
                    <td><span className={`sync-status ${entry.outcome === "SUCCESS" ? "success" : entry.outcome === "FAILED" ? "failed" : ""}`}>{entry.outcome}</span></td>
                    <td>
                      <details>
                        <summary>View</summary>
                        <pre className="audit-change-details">{JSON.stringify({ old: entry.old_values, new: entry.new_values, reason: entry.reason }, null, 2)}</pre>
                      </details>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : <div className="empty-state">No audit records match these filters.</div>}
          <div className="audit-pagination">
            <span>{result.total} records · Page {page} of {pageCount}</span>
            <div>
              <button className="button" type="button" disabled={page <= 1 || loading} onClick={() => setPage((value) => value - 1)}>Previous</button>
              <button className="button" type="button" disabled={page >= pageCount || loading} onClick={() => setPage((value) => value + 1)}>Next</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
