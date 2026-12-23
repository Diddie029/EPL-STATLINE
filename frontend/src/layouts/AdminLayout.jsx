import { Link, NavLink, Outlet } from "react-router-dom";
import {
  Activity,
  ArrowLeft,
  BarChart3,
  Bell,
  Code2,
  Database,
  HardDrive,
  LayoutDashboard,
  LogOut,
  RefreshCw,
  ScrollText,
  Settings,
  ShieldAlert,
  Trophy,
  Users,
} from "lucide-react";
import { ThemeToggle } from "../components/ThemeToggle";
import { useAuth } from "../context/AuthContext";

const links = [
  ["", "System Overview", LayoutDashboard],
  ["users", "User Management", Users],
  ["data", "Data Management", Database],
  ["sync", "Synchronization", RefreshCw],
  ["monitoring", "System Monitoring", Activity],
  ["security", "Security Events", ShieldAlert],
  ["incidents", "Incidents", ShieldAlert],
  ["settings", "Platform Settings", Settings],
  ["analytics", "Usage Analytics", BarChart3],
  ["developer", "Developer Tools", Code2],
  ["backups", "Backup Status", HardDrive],
  ["notifications", "Notifications", Bell],
  ["audit-logs", "Audit Log", ScrollText],
];

export function AdminLayout() {
  const { user, logout } = useAuth();
  const signOut = () => {
    logout();
  };
  return (
    <div className="app-shell admin-shell">
      <aside className="sidebar">
        <Link className="brand" to="/admin"><span className="brand-mark">ES</span><span>EPL <b>ADMIN</b></span></Link>
        <nav aria-label="Administration">
          {links.map(([to, label, Icon]) => (
            <NavLink key={to} to={to ? `/admin/${to}` : "/admin"} end={!to}>
              <Icon size={17} aria-hidden="true" /><span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-section-label">Explore the league</div>
        <nav className="sidebar-switch-nav" aria-label="Switch workspace">
          <Link to="/"><ArrowLeft size={17} aria-hidden="true" /><span>Premier League</span></Link>
          <Link to="/fpl"><Trophy size={17} aria-hidden="true" /><span>Fantasy Premier League</span></Link>
        </nav>
      </aside>
      <div className="workspace">
        <header className="workspace-header">
          <span className="workspace-user">{user?.username}</span>
          <Link className="workspace-switch" to="/" aria-label="Return to Premier League"><ArrowLeft size={17} aria-hidden="true" /><span>Premier League</span></Link>
          <Link className="workspace-switch" to="/fpl" aria-label="Open Fantasy Premier League"><Trophy size={17} aria-hidden="true" /><span>FPL</span></Link>
          <ThemeToggle />
          <button className="button ghost sign-out-button" type="button" aria-label="Log out" onClick={signOut}><LogOut size={16} aria-hidden="true" /><span>Log out</span></button>
        </header>
        <main className="content"><Outlet /></main>
      </div>
    </div>
  );
}
