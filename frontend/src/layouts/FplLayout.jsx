import { Link, NavLink, Outlet } from "react-router-dom";
import { ThemeToggle } from "../components/ThemeToggle";

const links = [
  ["", "My Team"],
  ["my-team", "My Team"],
  ["optimizer", "Team Optimizer"],
  ["scout", "Scout Picks"],
];

export function FplLayout() {
  return (
    <div className="app-shell">
      <aside className="sidebar fpl-sidebar">
        <Link className="brand" to="/"><span className="brand-mark">ES</span><span>FPL <b>STATLINE</b></span></Link>
        <nav>
          {links.slice(1).map(([to, label]) => (
            <NavLink key={to} to={`/fpl/${to}`}>{label}</NavLink>
          ))}
        </nav>
      </aside>
      <div className="workspace">
        <header className="workspace-header"><Link to="/">Premier League</Link><ThemeToggle /></header>
        <main className="content"><Outlet /></main>
      </div>
    </div>
  );
}
