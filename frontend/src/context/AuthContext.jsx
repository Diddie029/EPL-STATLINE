import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState(null);

  useEffect(() => {
    const token = localStorage.getItem("epl-statline-token");
    if (!token) {
      setLoading(false);
      return;
    }
    api.get("/auth/me")
      .then(setUser)
      .catch(() => localStorage.removeItem("epl-statline-token"))
      .finally(() => setLoading(false));
  }, []);

  const login = async (credentials) => {
    const result = await api.post("/auth/login", credentials);
    localStorage.setItem("epl-statline-token", result.access_token);
    setUser(result.user);
    setNotice({ type: "success", message: "Signed in successfully. Welcome back to the match centre." });
    return result.user;
  };

  const register = async (details) => {
    const result = await api.post("/auth/register", details);
    localStorage.setItem("epl-statline-token", result.access_token);
    setUser(result.user);
    setNotice({ type: "success", message: "Account created successfully. Your EPL STATLINE match centre is ready." });
    return result.user;
  };

  const logout = () => {
    localStorage.removeItem("epl-statline-token");
    setUser(null);
    setNotice({ type: "success", message: "You are signed out. See you next matchday." });
  };

  const clearNotice = useCallback(() => setNotice(null), []);

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, notice, clearNotice }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
