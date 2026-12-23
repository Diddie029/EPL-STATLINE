import { useEffect, useRef } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { PublicLayout } from "./layouts/PublicLayout";
import { FplLayout } from "./layouts/FplLayout";
import { AdminLayout } from "./layouts/AdminLayout";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { OverviewPage } from "./pages/premier-league/OverviewPage";
import { PlaceholderPage } from "./pages/premier-league/PlaceholderPage";
import { FplPage } from "./pages/fpl/FplPage";
import { FplOptimizerPage } from "./pages/fpl/FplOptimizerPage";
import { FplScoutPage } from "./pages/fpl/FplScoutPage";
import { AdminPage } from "./pages/admin/AdminPage";
import { UsersPage } from "./pages/admin/UsersPage";
import { AuditLogsPage } from "./pages/admin/AuditLogsPage";
import { AuthPage } from "./pages/auth/AuthPage";
import { StandingsPage } from "./pages/premier-league/StandingsPage";
import { FixturesPage } from "./pages/premier-league/FixturesPage";
import { ClubsPage } from "./pages/premier-league/ClubsPage";
import { ClubDetailPage } from "./pages/premier-league/ClubDetailPage";
import { PlayersPage } from "./pages/premier-league/PlayersPage";
import { PlayerDetailPage } from "./pages/premier-league/PlayerDetailPage";
import { StatisticsPage } from "./pages/premier-league/StatisticsPage";
import { PredictionsPage } from "./pages/premier-league/PredictionsPage";
import { AdminOperationsPage } from "./pages/admin/AdminOperationsPage";
import { useAuth } from "./context/AuthContext";
import { api } from "./services/api";
import { AuthNotice } from "./components/AuthNotice";

export default function App() {
  const location = useLocation();
  const { user } = useAuth();
  const lastTracked = useRef("");

  useEffect(() => {
    if (!user) return;
    const path = location.pathname;
    let section;
    if (path.startsWith("/admin")) section = "admin";
    else if (path === "/fpl/optimizer") section = "fpl_optimizer";
    else if (path === "/fpl/scout") section = "fpl_scout";
    else if (path.startsWith("/fpl")) section = "fpl";
    else if (path.startsWith("/fixtures")) section = "fixtures";
    else if (path.startsWith("/standings")) section = "standings";
    else if (path.startsWith("/statistics")) section = "statistics";
    else if (path.startsWith("/clubs")) section = "clubs";
    else if (path.startsWith("/players")) section = "players";
    else if (path === "/") section = "overview";
    else return;

    const eventKey = `${user.id}:${path}`;
    if (lastTracked.current === eventKey) return;
    lastTracked.current = eventKey;
    api.post("/analytics/events", { section, event_type: "page_view" })
      .catch((error) => console.warn("Usage analytics event could not be recorded:", error.message));
  }, [location.pathname, user]);

  return (
    <>
    <AuthNotice />
    <Routes>
      <Route element={<PublicLayout />}>
        <Route index element={<OverviewPage />} />
        <Route path="live" element={<PlaceholderPage title="Live Centre" description="Live match events are not simulated. A verified real-time source can be connected here." />} />
        <Route path="fixtures" element={<FixturesPage />} />
        <Route path="standings" element={<StandingsPage />} />
        <Route path="statistics" element={<StatisticsPage />} />
        <Route path="clubs" element={<ClubsPage />} />
        <Route path="clubs/:clubId" element={<ClubDetailPage />} />
        <Route path="players" element={<PlayersPage />} />
        <Route path="players/:playerId" element={<PlayerDetailPage />} />
        <Route path="predictions" element={<PredictionsPage />} />
      </Route>

      <Route element={<ProtectedRoute roles={["USER", "ANALYST", "ADMIN", "SUPER_ADMIN"]} />}>
        <Route path="/fpl" element={<FplLayout />}>
          <Route index element={<FplPage />} />
          <Route path="my-team" element={<FplPage />} />
          <Route path="optimizer" element={<FplOptimizerPage />} />
          <Route path="scout" element={<FplScoutPage />} />
        </Route>
      </Route>

      <Route element={<ProtectedRoute roles={["ADMIN", "SUPER_ADMIN"]} />}>
        <Route path="/admin" element={<AdminLayout />}>
          <Route index element={<AdminPage />} />
          <Route path="users" element={<UsersPage />} />
          <Route path="audit-logs" element={<AuditLogsPage />} />
          <Route path="data" element={<AdminOperationsPage />} />
          <Route path="sync" element={<AdminOperationsPage />} />
          <Route path="monitoring" element={<AdminOperationsPage />} />
          <Route path="security" element={<AdminOperationsPage />} />
          <Route path="incidents" element={<AdminOperationsPage />} />
          <Route path="settings" element={<AdminOperationsPage />} />
          <Route path="analytics" element={<AdminOperationsPage />} />
          <Route path="developer" element={<AdminOperationsPage />} />
          <Route path="backups" element={<AdminOperationsPage />} />
          <Route path="notifications" element={<AdminOperationsPage />} />
          <Route path="*" element={<PlaceholderPage title="Admin Section" description="This administrative module is prepared for implementation." />} />
        </Route>
      </Route>

      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
    </>
  );
}