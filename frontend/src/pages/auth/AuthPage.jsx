import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { ThemeToggle } from "../../components/ThemeToggle";

export function AuthPage({ mode }) {
  const isRegister = mode === "register";
  const [form, setForm] = useState({ username: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const { user, login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  if (user) return <Navigate to={location.state?.from || "/"} replace />;

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (isRegister) await register(form);
      else await login({ email: form.email, password: form.password });
      navigate(location.state?.from || "/", { replace: true });
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-page">
      <Link className="brand auth-brand" to="/"><span className="brand-mark">ES</span><span>EPL <b>STATLINE</b></span></Link>
      <div className="auth-theme"><ThemeToggle /></div>
      <form className="auth-card" onSubmit={submit}>
        <p className="eyebrow">EPL STATLINE</p>
        <h1>{isRegister ? "Create account" : "Welcome back"}</h1>
        {isRegister && (
          <label>Username<input required minLength="3" value={form.username} onChange={(event) => setForm({ ...form, username: event.target.value })} /></label>
        )}
        <label>Email<input required type="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label>
        <label>Password<input required type="password" minLength="8" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} /></label>
        {error && <div className="error-state">{error}</div>}
        <button className="button primary" type="submit" disabled={busy}>{busy ? "Please wait..." : isRegister ? "Create account" : "Sign in"}</button>
        <p className="auth-switch">
          {isRegister ? "Already have an account?" : "New to EPL STATLINE?"}
          <Link to={isRegister ? "/login" : "/register"}>{isRegister ? " Sign in" : " Create account"}</Link>
        </p>
      </form>
    </div>
  );
}
