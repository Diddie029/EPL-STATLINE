import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { BarChart3, Building2, CalendarDays, Home, LogIn, LogOut, Menu, Radio, Shield, Sparkles, Trophy, UsersRound } from "lucide-react";
import { useState } from "react";
import { ThemeToggle } from "../components/ThemeToggle";
import { useAuth } from "../context/AuthContext";

const links = [
  ["/", "Overview", Home],
  ["/live", "Live Centre", Radio],
  ["/fixtures", "Fixtures", CalendarDays],
  ["/standings", "Standings", Trophy],
  ["/clubs", "Clubs", Building2],
  ["/statistics", "Statistics", BarChart3],
  ["/players", "Players", UsersRound],
  ["/fpl", "FPL", Sparkles],
  ["/predictions", "Predictions", BarChart3],
];

export function PublicLayout() {
  const [open, setOpen] = useState(false);
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const signOut = () => {
    logout();
    navigate("/login", { replace: true });
  };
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
          {links.map(([to, label, Icon]) => (
            <NavLink key={to} to={to} end={to === "/"} onClick={() => setOpen(false)}>
              <Icon size={16} aria-hidden="true" /><span>{label}</span>
            </NavLink>
          ))}
          {["ADMIN", "SUPER_ADMIN"].includes(user?.role) && (
            <NavLink to="/admin" onClick={() => setOpen(false)}><Shield size={16} aria-hidden="true" /><span>Admin</span></NavLink>
          )}
        </nav>
        <div className="header-actions">
          <ThemeToggle />
          {user ? (
            <button className="button ghost sign-out-button" type="button" aria-label="Log out" onClick={signOut}><LogOut size={16} aria-hidden="true" /><span>Log out</span></button>
          ) : (
            <Link className="button ghost sign-out-button" to="/login" aria-label="Log in"><LogIn size={16} aria-hidden="true" /><span>Log in</span></Link>
          )}
        </div>
      </header>
      <main className="content"><Outlet /></main>
    </div>
  );
}
