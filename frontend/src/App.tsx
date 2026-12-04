import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import { DashboardLayout } from "./layouts/DashboardLayout";
import { AiAssistantPage } from "./pages/AiAssistantPage";
import { BusinessRegisterPage } from "./pages/BusinessRegisterPage";
import { DashboardOverviewPage } from "./pages/DashboardOverviewPage";
import { LandingPage } from "./pages/LandingPage";
import { LoginPage } from "./pages/LoginPage";
import { MsmeConnectWorkspace } from "./modules/msme_connect/MsmeConnectWorkspace";
import { SchemeSenseWorkspace } from "./modules/schemesense/SchemeSenseWorkspace";
import { SupplyGuardWorkspace } from "./modules/supplyguard/SupplyGuardWorkspace";
import { TenderPilotWorkspace } from "./modules/tenderpilot/TenderPilotWorkspace";
import { MyBusinessPage } from "./pages/MyBusinessPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { RegisterPage } from "./pages/RegisterPage";
import { SettingsPage } from "./pages/SettingsPage";
import { ProtectedRoute } from "./routes/ProtectedRoute";

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public Routes */}
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          {/* Authenticated Routes */}
          <Route element={<ProtectedRoute />}>
            <Route
              path="/business/register"
              element={<BusinessRegisterPage />}
            />

            <Route path="/dashboard" element={<DashboardLayout />}>
              <Route index element={<DashboardOverviewPage />} />
              <Route path="business" element={<MyBusinessPage />} />
              <Route path="supplyguard" element={<SupplyGuardWorkspace />} />
              <Route path="tenderpilot" element={<TenderPilotWorkspace />} />
              <Route path="msme-connect" element={<MsmeConnectWorkspace />} />
              <Route path="schemesense" element={<SchemeSenseWorkspace />} />
              <Route path="notifications" element={<NotificationsPage />} />
              <Route path="assistant" element={<AiAssistantPage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>
          </Route>

          {/* Fallback */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
