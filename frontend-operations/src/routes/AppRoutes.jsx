import React from "react";
import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { useOrganization } from "../contexts/OrganizationContext";
import { OperationsLayout } from "../components/OperationsLayout";
import { ComingSoonPage, OperationsDashboardPage } from "../pages/OperationsPages";
import { MaintenanceQueuePage } from "../pages/MaintenanceQueuePage";
import { WorkOrdersPage } from "../pages/WorkOrdersPage";
import { PropertyMaintenanceHistoryPage } from "../pages/PropertyMaintenanceHistoryPage";
import { ContractorDetailPage, ContractorsPage } from "../pages/ContractorsPage";
import {
  InspectionDetailPage,
  InspectionsPage,
} from "../pages/InspectionsPage";
import {
  HandoverDetailPage,
  HandoversPage,
} from "../pages/HandoversPage";
import { LoginPage } from "../pages/LoginPage";
import {
  OperationsForgotPasswordPage,
  OperationsInvitationPage,
  OperationsResetPasswordPage,
} from "../pages/AuthPages";

function LoadingPage() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-surface-50">
      <p className="text-sm text-surface-500">Loading operations workspace...</p>
    </main>
  );
}

function OperationsRoute() {
  const location = useLocation();
  const {
    isAuthenticated,
    isOperationsUser,
    token,
    sessionError,
    refreshSession,
    logout,
    loading: authLoading,
  } = useAuth();
  const {
    activeOrg,
    error: organizationError,
    loading: orgLoading,
    retry: retryOrganizations,
  } = useOrganization();
  if (authLoading || orgLoading) return <LoadingPage />;
  if (sessionError && token && !isAuthenticated) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-surface-50 p-6">
        <section className="w-full max-w-md rounded-2xl border border-surface-200 bg-white p-6 text-center shadow-soft">
          <h1 className="text-lg font-semibold text-surface-900">Unable to verify your session</h1>
          <p role="alert" className="mt-2 text-sm text-surface-600">{sessionError}</p>
          <div className="mt-5 flex justify-center gap-3">
            <button type="button" onClick={refreshSession} className="min-h-10 rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white">
              Try again
            </button>
            <button type="button" onClick={logout} className="min-h-10 rounded-lg border border-surface-300 px-4 text-sm font-semibold text-surface-700">
              Sign out
            </button>
          </div>
        </section>
      </main>
    );
  }
  if (!isAuthenticated) return <Navigate to="/login" state={{ from: location }} replace />;
  if (!isOperationsUser) return <Navigate to="/access-denied" replace />;
  if (!activeOrg && organizationError) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-surface-50 p-6">
        <section className="w-full max-w-md rounded-2xl border border-surface-200 bg-white p-6 text-center shadow-soft">
          <h1 className="text-lg font-semibold text-surface-900">Unable to load your organization</h1>
          <p role="alert" className="mt-2 text-sm text-surface-600">{organizationError}</p>
          <button type="button" onClick={retryOrganizations} className="mt-5 min-h-10 rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white">
            Try again
          </button>
        </section>
      </main>
    );
  }
  if (!activeOrg) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-surface-50 p-6">
        <section className="w-full max-w-md rounded-2xl border border-surface-200 bg-white p-6 text-center shadow-soft">
          <h1 className="text-lg font-semibold text-surface-900">No active organization access</h1>
          <p className="mt-2 text-sm text-surface-600">Ask an organization administrator to invite you to the Operations Portal.</p>
          <button type="button" onClick={logout} className="mt-5 min-h-10 rounded-lg border border-surface-300 px-4 text-sm font-semibold text-surface-700">
            Sign out
          </button>
        </section>
      </main>
    );
  }
  return <Outlet />;
}

function AccessDeniedPage() {
  const { logout } = useAuth();
  return (
    <main className="flex min-h-screen items-center justify-center bg-surface-50 p-6">
      <section className="w-full max-w-lg rounded-2xl border border-surface-200 bg-white p-8 text-center shadow-soft">
        <h1 className="text-xl font-bold text-surface-950">Operations access required</h1>
        <p className="mt-3 text-sm text-surface-600">
          Sign in with an Estate Officer, Property Manager, Contractor, Organization Administrator, or Super Administrator account.
        </p>
        <button type="button" onClick={logout} className="mt-5 min-h-11 rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white">
          Sign out
        </button>
      </section>
    </main>
  );
}

function ContractorRestrictedRoute({ children }) {
  const { activeMembership } = useOrganization();
  if (activeMembership?.role === "CONTRACTOR") {
    return <Navigate to="/work-orders" replace />;
  }
  return children;
}

function OperationsDashboardRoute() {
  const { activeMembership } = useOrganization();
  if (activeMembership?.role === "CONTRACTOR") {
    return <Navigate to="/work-orders" replace />;
  }
  return <OperationsDashboardPage />;
}

function GuestRoute({ children }) {
  const { isAuthenticated, isOperationsUser, loading } = useAuth();
  if (loading) return <LoadingPage />;
  if (isAuthenticated) {
    return <Navigate to={isOperationsUser ? "/dashboard" : "/access-denied"} replace />;
  }
  return children;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<GuestRoute><LoginPage /></GuestRoute>} />
      <Route path="/forgot-password" element={<GuestRoute><OperationsForgotPasswordPage /></GuestRoute>} />
      <Route path="/reset-password" element={<GuestRoute><OperationsResetPasswordPage /></GuestRoute>} />
      <Route path="/activate-account" element={<OperationsInvitationPage />} />
      <Route path="/access-denied" element={<AccessDeniedPage />} />
      <Route element={<OperationsRoute />}>
        <Route element={<OperationsLayout />}>
          <Route path="/dashboard" element={<OperationsDashboardRoute />} />
          <Route
            path="/maintenance"
            element={
              <ContractorRestrictedRoute>
                <MaintenanceQueuePage />
              </ContractorRestrictedRoute>
            }
          />
          <Route path="/work-orders" element={<WorkOrdersPage />} />
          <Route
            path="/properties/:propertyId/maintenance-history"
            element={
              <ContractorRestrictedRoute>
                <PropertyMaintenanceHistoryPage />
              </ContractorRestrictedRoute>
            }
          />
          <Route
            path="/contractors"
            element={
              <ContractorRestrictedRoute>
                <ContractorsPage />
              </ContractorRestrictedRoute>
            }
          />
          <Route
            path="/contractors/:contractorId"
            element={
              <ContractorRestrictedRoute>
                <ContractorDetailPage />
              </ContractorRestrictedRoute>
            }
          />
          <Route
            path="/inspections"
            element={
              <ContractorRestrictedRoute>
                <InspectionsPage />
              </ContractorRestrictedRoute>
            }
          />
          <Route
            path="/inspections/:inspectionId"
            element={
              <ContractorRestrictedRoute>
                <InspectionDetailPage />
              </ContractorRestrictedRoute>
            }
          />
          <Route
            path="/handovers"
            element={
              <ContractorRestrictedRoute>
                <HandoversPage />
              </ContractorRestrictedRoute>
            }
          />
          <Route
            path="/handovers/:inspectionId"
            element={
              <ContractorRestrictedRoute>
                <HandoverDetailPage />
              </ContractorRestrictedRoute>
            }
          />
          <Route path="/announcements" element={<ComingSoonPage title="Announcements" />} />
        </Route>
      </Route>
      <Route path="/" element={<Navigate to="/dashboard" replace />} />
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}
