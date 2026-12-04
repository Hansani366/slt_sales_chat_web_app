import { Navigate, Outlet, Route, Routes } from "react-router";

import AppShell from "@/components/AppShell";
import ChatView from "@/components/ChatView";
import KnowledgePage from "@/pages/admin/KnowledgePage";
import UsersPage from "@/pages/admin/UsersPage";
import CustomerPage from "@/pages/CustomerPage";
import CustomersPage from "@/pages/CustomersPage";
import ForgotPasswordPage from "@/pages/ForgotPasswordPage";
import HistoryPage from "@/pages/HistoryPage";
import LoginPage from "@/pages/LoginPage";
import NotFoundPage from "@/pages/NotFoundPage";
import ReportsPage from "@/pages/ReportsPage";
import ResetPasswordPage from "@/pages/ResetPasswordPage";

// Every page loads its data in the browser after login. The API checks the role on
// every request (FR-002). The menu in AppShell only hides links the role cannot use.
export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/chat" replace />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />

      <Route
        element={
          <AppShell>
            <Outlet />
          </AppShell>
        }
      >
        {/* /chat starts a new chat. /chat/<id> opens a saved one. One route serves both,
            so the first question of a new chat keeps streaming when the URL changes. */}
        <Route path="/chat/*" element={<ChatView />} />
        <Route path="/history" element={<HistoryPage />} />
        <Route path="/customers" element={<CustomersPage />} />
        <Route path="/customers/:id" element={<CustomerPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/admin/knowledge" element={<KnowledgePage />} />
        <Route path="/admin/users" element={<UsersPage />} />
      </Route>

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
