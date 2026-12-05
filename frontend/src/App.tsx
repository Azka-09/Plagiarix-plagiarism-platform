import type { ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Spinner } from "./components/ui";
import { useAuth } from "./context/AuthContext";
import { AppLayout } from "./layouts/AppLayout";
import AdminPage from "./pages/Admin";
import CodeComparePage from "./pages/CodeCompare";
import DashboardPage from "./pages/Dashboard";
import DocumentComparePage from "./pages/DocumentCompare";
import HistoryPage from "./pages/History";
import LandingPage from "./pages/Landing";
import MonitorPage from "./pages/Monitor";
import NewAnalysisPage from "./pages/NewAnalysis";
import NotFoundPage from "./pages/NotFound";
import ResultsPage from "./pages/Results";

function Protected({ children, staff = false }: { children: ReactNode; staff?: boolean }) {
  const { user, loading } = useAuth();
  if (loading) return <Spinner label="Restoring your session…" />;
  if (!user) return <Navigate to="/" replace />;
  if (staff && user.role === "student") return <Navigate to="/dashboard" replace />;
  return <>{children}</>;
}

export default function App() {
  const { user } = useAuth();
  return (
    <Routes>
      <Route path="/" element={user ? <Navigate to="/dashboard" replace /> : <LandingPage />} />
      <Route
        element={
          <Protected>
            <AppLayout />
          </Protected>
        }
      >
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/analysis/new" element={<NewAnalysisPage />} />
        <Route path="/analysis/:id/monitor" element={<MonitorPage />} />
        <Route path="/analysis/:id/results" element={<ResultsPage />} />
        <Route path="/compare/documents" element={<DocumentComparePage />} />
        <Route path="/compare/code" element={<CodeComparePage />} />
        <Route path="/history" element={<HistoryPage />} />
        <Route
          path="/admin"
          element={
            <Protected staff>
              <AdminPage />
            </Protected>
          }
        />
      </Route>
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
