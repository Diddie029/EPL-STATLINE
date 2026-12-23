import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { ArrowLeft, BarChart3, LogOut, Shield, Shirt, Trophy } from "lucide-react";
import { ThemeToggle } from "../components/ThemeToggle";
import { useAuth } from "../context/AuthContext";

const links = [
  ["my-team", "My Team", Shirt],
  ["optimizer", "Team Optimizer", BarChart3],
  ["scout", "Scout Picks", Trophy],
];

export function FplLayout() {
  const { logout } = useAuth();
  const navigate = useNavigate();
  const signOut = () => {
    logout();
    navigate("/login", { replace: true });
  };
  return (
    <div className="app-shell">
      <aside className="sidebar fpl-sidebar">
        <Link className="brand" to="/"><span className="brand-mark">ES</span><span>FPL <b>STATLINE</b></span></Link>
        <nav aria-label="Fantasy Premier League">
          {links.map(([to, label, Icon]) => (
            <NavLink key={to} to={`/fpl/${to}`}><Icon size={17} aria-hidden="true" /><span>{label}</span></NavLink>
          ))}
        </nav>
        <div className="sidebar-section-label">Switch workspace</div>
        <nav className="sidebar-switch-nav" aria-label="Switch workspace">
          <Link to="/"><ArrowLeft size={17} aria-hidden="true" /><span>Premier League</span></Link>
          <Link to="/admin"><Shield size={17} aria-hidden="true" /><span>Admin Centre</span></Link>
        </nav>
      </aside>
      <div className="workspace">
        <header className="workspace-header">
          <Link className="workspace-switch" to="/"><ArrowLeft size={17} aria-hidden="true" /><span>Premier League</span></Link>
          <ThemeToggle />
          <button className="button ghost sign-out-button" type="button" aria-label="Log out" onClick={signOut}><LogOut size={16} aria-hidden="true" /><span>Log out</span></button>
        </header>
        <main className="content"><Outlet /></main>
      </div>
    </div>
  );
}
