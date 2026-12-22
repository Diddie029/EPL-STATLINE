import { Link, NavLink, Outlet } from "react-router-dom";
import { Menu } from "lucide-react";
import { useState } from "react";
import { ThemeToggle } from "../components/ThemeToggle";
import { useAuth } from "../context/AuthContext";

const links = [
  ["/", "Overview"],
  ["/live", "Live Centre"],
  ["/fixtures", "Fixtures"],
  ["/standings", "Standings"],
  ["/statistics", "Statistics"],
  ["/players", "Players"],
  ["/predictions", "Predictions"],
];

export function PublicLayout() {
  const [open, setOpen] = useState(false);
  const { user, logout } = useAuth();
  return (
    <div className="app-shell">
      <header className="topbar">
        <Link className="brand" to="/" onClick={() => setOpen(false)}>
          <span className="brand-mark">ES</span>
          <span>EPL <b>STATLINE</b></span>
        </Link>
        <button className="icon-button menu-button" type="button" onClick={() => setOpen(!open)} aria-label="Toggle navigation">
          <Menu size={20} />
        </button>
        <nav className={open ? "main-nav open" : "main-nav"}>
          {links.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === "/"} onClick={() => setOpen(false)}>{label}</NavLink>
          ))}
        </nav>
        <div className="header-actions">
          <ThemeToggle />
          {user ? (
            <button className="button ghost" type="button" onClick={logout}>Logout</button>
          ) : (
            <Link className="button ghost" to="/login">Log in</Link>
          )}
        </div>
      </header>
      <main className="content"><Outlet /></main>
    </div>
  );
}
