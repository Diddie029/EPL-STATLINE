import { createContext, useContext, useEffect, useState } from "react";
import { api } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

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
    return result.user;
  };

  const register = async (details) => {
    const result = await api.post("/auth/register", details);
    localStorage.setItem("epl-statline-token", result.access_token);
    setUser(result.user);
    return result.user;
  };

  const logout = () => {
    localStorage.removeItem("epl-statline-token");
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
