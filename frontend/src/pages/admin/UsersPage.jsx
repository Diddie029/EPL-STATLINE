import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import { ErrorState, LoadingState } from "../../components/DataState";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";

const roles = ["USER", "ANALYST", "ADMIN", "SUPER_ADMIN", "GUEST"];

function formatDate(value) {
  return value ? new Intl.DateTimeFormat("en", { dateStyle: "medium" }).format(new Date(value)) : "Unavailable";
}

export function UsersPage() {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState([]);
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [selectedRoles, setSelectedRoles] = useState({});
  const [loading, setLoading] = useState(true);
  const [savingId, setSavingId] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [securityActivity, setSecurityActivity] = useState(null);
  const [securityLoading, setSecurityLoading] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(search), 250);
    return () => clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    setLoading(true);
    setError("");
    const params = new URLSearchParams({ page_size: "100" });
    if (debounced) params.set("search", debounced);
    api.get(`/admin/users?${params}`)
      .then((result) => setUsers(result.items || []))
      .catch((reason) => setError(reason.message))
      .finally(() => setLoading(false));
  }, [debounced]);

  async function updateUser(account, update) {
    setSavingId(account.id);
    setError("");
    setNotice("");
    try {
      await api.patch(`/admin/users/${account.id}`, update);
      setNotice(`Updated ${account.username}.`);
      const params = new URLSearchParams({ page_size: "100" });
      if (debounced) params.set("search", debounced);
      const result = await api.get(`/admin/users?${params}`);
      setUsers(result.items || []);
      setSelectedRoles((current) => ({ ...current, [account.id]: undefined }));
    } catch (reason) {
      setError(reason.message);
    } finally {
      setSavingId(null);
    }
  }

  async function loadSecurityActivity(account) {
    setSecurityLoading(true);
    setSecurityActivity({ user: account, items: [] });
    setError("");
    try {
      const result = await api.get(`/admin/users/${account.id}/security-events?page_size=20`);
      setSecurityActivity({ user: account, items: result.items || [] });
    } catch (reason) {
      setError(reason.message);
      setSecurityActivity(null);
    } finally {
      setSecurityLoading(false);
    }
  }

  const availableRoles = currentUser?.role === "SUPER_ADMIN" ? roles : roles.filter((role) => role !== "SUPER_ADMIN");

  return (
    <div>
      <div className="page-heading"><div><p className="eyebrow">Administration</p><h1>User Management</h1></div></div>
      <div className="search-bar"><Search size={18} /><input aria-label="Search users" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search username or email" /></div>
      {error && <ErrorState message={error} />}
      {notice && <p className="admin-notice">{notice}</p>}
      {loading ? <LoadingState label="Loading users..." /> : (
        <div className="panel admin-table-wrap">
          {users.length ? (
            <table className="admin-table">
              <thead><tr><th>User</th><th>Role</th><th>Status</th><th>Joined</th><th>Last login</th><th>Actions</th></tr></thead>
              <tbody>{users.map((account) => {
                const isSelf = account.id === currentUser?.id;
                const isProtected = currentUser?.role !== "SUPER_ADMIN" && account.role === "SUPER_ADMIN";
                const role = selectedRoles[account.id] || account.role;
                return (
                  <tr key={account.id}>
                    <td><strong>{account.username}</strong><small className="admin-user-email">{account.email}</small></td>
                    <td>
                      <div className="admin-role-control">
                        <select aria-label={`Role for ${account.username}`} value={role} disabled={isProtected || savingId === account.id} onChange={(event) => setSelectedRoles((current) => ({ ...current, [account.id]: event.target.value }))}>
                          {availableRoles.map((option) => <option key={option} value={option}>{option.replace("_", " ")}</option>)}
                        </select>
                        <button className="button" type="button" disabled={isProtected || savingId === account.id || role === account.role} onClick={() => updateUser(account, { role })}>Save role</button>
                      </div>
                    </td>
                    <td><span className={`sync-status ${account.is_active ? "success" : "failed"}`}>{account.is_active ? "Active" : "Inactive"}</span></td>
                    <td>{formatDate(account.created_at)}</td>
                    <td>{account.last_login_at ? formatDate(account.last_login_at) : "Never"}</td>
                    <td><div className="admin-toolbar"><button className="button" type="button" onClick={() => loadSecurityActivity(account)}>Security activity</button><button className="button" type="button" disabled={isSelf || isProtected || savingId === account.id} onClick={() => updateUser(account, { is_active: !account.is_active })}>{account.is_active ? "Deactivate" : "Activate"}</button></div></td>
                  </tr>
                );
              })}</tbody>
            </table>
          ) : <div className="empty-state">No users match this search.</div>}
        </div>
      )}
      {securityActivity && <section className="panel">
        <div className="page-heading"><h2>Security activity: {securityActivity.user.username}</h2><button className="button" type="button" onClick={() => setSecurityActivity(null)}>Close</button></div>
        {securityLoading ? <LoadingState label="Loading security events..." /> : securityActivity.items.length ? <div className="admin-table-wrap"><table className="admin-table"><thead><tr><th>Time</th><th>Event</th><th>Result</th><th>IP</th><th>Request ID</th></tr></thead><tbody>{securityActivity.items.map((event) => <tr key={event.id}><td>{formatDate(event.created_at)}</td><td>{event.event_type}</td><td>{event.success ? "Success" : "Failed"}</td><td>{event.ip_address || "Unavailable"}</td><td>{event.request_id}</td></tr>)}</tbody></table></div> : <div className="empty-state">No security events are recorded for this user.</div>}
      </section>}
    </div>
  );
}
