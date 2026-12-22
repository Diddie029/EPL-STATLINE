import { Link, NavLink, Outlet } from "react-router-dom";
import { ThemeToggle } from "../components/ThemeToggle";
import { useAuth } from "../context/AuthContext";

const links = [
  ["", "Admin Overview"],
  ["users", "User Management"],
  ["roles", "Roles and Permissions"],
  ["clubs", "Club Management"],
  ["players", "Player Management"],
  ["seasons", "Season Management"],
  ["gameweeks", "Gameweek Management"],
  ["api", "API Management"],
  ["sync", "Data Synchronization"],
  ["predictions", "Prediction Management"],
  ["reports", "Reports"],
  ["audit", "Audit Logs"],
  ["settings", "System Settings"],
];

export function AdminLayout() {
  const { user, logout } = useAuth();
  return (
    <div className="app-shell admin-shell">
      <aside className="sidebar">
        <Link className="brand" to="/admin"><span className="brand-mark">ES</span><span>EPL <b>ADMIN</b></span></Link>
        <nav>
          {links.map(([to, label]) => (
            <NavLink key={to} to={to ? `/admin/${to}` : "/admin"} end={!to}>{label}</NavLink>
          ))}
        </nav>
      </aside>
      <div className="workspace">
        <header className="workspace-header">
          <span>{user?.username}</span>
          <ThemeToggle />
          <button className="button ghost" type="button" onClick={logout}>Logout</button>
        </header>
        <main className="content"><Outlet /></main>
      </div>
    </div>
  );
}
