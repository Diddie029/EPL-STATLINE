import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { Eye, EyeOff, LogIn, ShieldCheck, Trophy, UserPlus } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { ThemeToggle } from "../../components/ThemeToggle";

export function AuthPage({ mode }) {
  const isRegister = mode === "register";
  const [form, setForm] = useState({ username: "", email: "", password: "", confirmPassword: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const { user, login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  if (user) return <Navigate to={location.state?.from || "/"} replace />;

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (isRegister) {
        if (form.password !== form.confirmPassword) {
          setError("Passwords do not match.");
          return;
        }
        await register({ username: form.username, email: form.email, password: form.password });
      }
      else await login({ email: form.email, password: form.password });
      navigate(location.state?.from || "/", { replace: true });
    } catch (requestError) {
      setError(requestError.message || "The request could not be completed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-pitch-lines" aria-hidden="true"><span /><span /><span /></div>
      <Link className="brand auth-brand" to="/"><span className="brand-mark">ES</span><span>EPL <b>STATLINE</b></span></Link>
      <div className="auth-theme"><ThemeToggle /></div>
      <form className="auth-card" onSubmit={submit}>
        <div className="auth-card-kicker">
          <span className="auth-emblem"><Trophy size={21} aria-hidden="true" /></span>
          <div><p className="eyebrow">EPL STATLINE · MATCHDAY</p><p className="auth-card-caption">Your stats. Your season.</p></div>
        </div>
        <h1>{isRegister ? "Create account" : "Welcome back"}</h1>
        <p className="auth-intro">{isRegister ? "Join the match centre for fixtures, standings and FPL insights." : "Sign in to pick up where your season left off."}</p>
        {isRegister && (
          <label>Username<input required minLength="3" maxLength="50" pattern="[A-Za-z0-9_-]+" title="Use 3-50 letters, numbers, underscores, or hyphens." autoComplete="username" value={form.username} onChange={(event) => setForm({ ...form, username: event.target.value })} /></label>
        )}
        <label>Email<input required type="email" autoComplete="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label>
        <div className="auth-field">
          <label htmlFor="auth-password">Password</label>
          <div className="auth-password-field">
            <input id="auth-password" required type={showPassword ? "text" : "password"} minLength="8" maxLength={isRegister ? "128" : undefined} autoComplete={isRegister ? "new-password" : "current-password"} value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} />
            <button className="password-visibility" type="button" aria-label={showPassword ? "Hide password" : "Show password"} onClick={() => setShowPassword(!showPassword)}>
              {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
            </button>
          </div>
        </div>
        {isRegister && (
          <div className="auth-field">
            <label htmlFor="auth-confirm-password">Repeat password</label>
            <div className="auth-password-field">
              <input id="auth-confirm-password" required type={showConfirmPassword ? "text" : "password"} minLength="8" maxLength="128" autoComplete="new-password" value={form.confirmPassword} onChange={(event) => setForm({ ...form, confirmPassword: event.target.value })} />
              <button className="password-visibility" type="button" aria-label={showConfirmPassword ? "Hide repeated password" : "Show repeated password"} onClick={() => setShowConfirmPassword(!showConfirmPassword)}>
                {showConfirmPassword ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
          </div>
        )}
        {error && <div className="error-state" role="alert">{error}</div>}
        <button className="button primary auth-submit" type="submit" disabled={busy}>
          {busy ? <ShieldCheck size={17} aria-hidden="true" /> : isRegister ? <UserPlus size={17} aria-hidden="true" /> : <LogIn size={17} aria-hidden="true" />}
          {busy ? "Please wait..." : isRegister ? "Create account" : "Sign in"}
        </button>
        <p className="auth-switch">
          {isRegister ? "Already have an account?" : "New to EPL STATLINE?"}
          <Link to={isRegister ? "/login" : "/register"}>{isRegister ? " Sign in" : " Create account"}</Link>
        </p>
      </form>
    </div>
  );
}
