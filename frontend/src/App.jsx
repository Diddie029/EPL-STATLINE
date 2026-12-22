import { Navigate, Route, Routes } from "react-router-dom";
import { PublicLayout } from "./layouts/PublicLayout";
import { FplLayout } from "./layouts/FplLayout";
import { AdminLayout } from "./layouts/AdminLayout";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { OverviewPage } from "./pages/premier-league/OverviewPage";
import { PlaceholderPage } from "./pages/premier-league/PlaceholderPage";
import { FplPage } from "./pages/fpl/FplPage";
import { AdminPage } from "./pages/admin/AdminPage";
import { AuthPage } from "./pages/auth/AuthPage";

export default function App() {
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route index element={<OverviewPage />} />
        <Route path="live" element={<PlaceholderPage title="Live Centre" description="Live match events are not simulated. A verified real-time source can be connected here." />} />
        <Route path="fixtures" element={<PlaceholderPage title="Fixtures" description="Fixture data will appear when a verified external source is connected." />} />
        <Route path="standings" element={<PlaceholderPage title="Standings" description="The league table is currently unavailable." />} />
        <Route path="statistics" element={<PlaceholderPage title="Statistics" description="Advanced Premier League statistics are planned for a later integration." />} />
        <Route path="players" element={<PlaceholderPage title="Players" description="Player profiles and performance data are not yet loaded." />} />
        <Route path="predictions" element={<PlaceholderPage title="Predictions" description="Prediction tools will be enabled after the analytics engine is implemented." />} />
      </Route>

      <Route element={<ProtectedRoute roles={["USER", "ANALYST", "ADMIN", "SUPER_ADMIN"]} />}>
        <Route path="/fpl" element={<FplLayout />}>
          <Route index element={<FplPage />} />
          <Route path="my-team" element={<FplPage />} />
          <Route path="optimizer" element={<PlaceholderPage title="Team Optimizer" description="Squad optimization tools are pending." />} />
          <Route path="scout" element={<PlaceholderPage title="Scout Picks" description="Scout recommendations are pending." />} />
        </Route>
      </Route>

      <Route element={<ProtectedRoute roles={["ADMIN", "SUPER_ADMIN"]} />}>
        <Route path="/admin" element={<AdminLayout />}>
          <Route index element={<AdminPage />} />
          <Route path="users" element={<PlaceholderPage title="User Management" description="Authenticated administrator-only user management." />} />
          <Route path="*" element={<PlaceholderPage title="Admin Section" description="This administrative module is prepared for implementation." />} />
        </Route>
      </Route>

      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}