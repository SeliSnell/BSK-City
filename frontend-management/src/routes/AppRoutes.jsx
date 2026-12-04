import React from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import { LoginPage } from "../pages/auth/LoginPage";
import { RegisterPage } from "../pages/auth/RegisterPage";
import { ForgotPasswordPage } from "../pages/auth/ForgotPasswordPage";
import { ResetPasswordPage } from "../pages/auth/ResetPasswordPage";
import { ActivateAccountPage } from "../pages/auth/ActivateAccountPage";
import { OrganizationInvitationPage } from "../pages/auth/OrganizationInvitationPage";
import { ManagementLayout } from "../components/layout/ManagementLayout";
import { OperationsLayout } from "../components/layout/OperationsLayout";
import { ResidentLayout } from "../components/layout/ResidentLayout";
const ManagementDashboardPage = React.lazy(() =>
  import("../pages/management/ManagementDashboardPage").then((module) => ({
    default: module.ManagementDashboardPage,
  }))
);
import { PaymentPages } from "../pages/management/PaymentPages";
import {
  EstateDetailPage,
  EstatesPage,
  PropertiesPage,
  PropertyDetailPage,
} from "../pages/management/PropertyPages";
import { PropertyFormPage } from "../pages/management/PropertyFormPage";
import {
  ManagementAnnouncementFormPage,
  ManagementAnnouncementsPage,
} from "../pages/management/AnnouncementPages";
import {
  ManagementAssignmentFormPage,
  ManagementAssignmentsPage,
  OwnerDetailPage,
  OwnerFormPage,
  OwnersPage,
} from "../pages/management/OwnerPages";
import {
  TenantDetailPage,
  TenantFormPage,
  TenantsPage,
} from "../pages/management/TenantPages";
import {
  TenanciesPage,
  TenancyDetailPage,
  TenancyFormPage,
} from "../pages/management/TenancyPages";
import { OperationsDashboardPage } from "../pages/operations/OperationsDashboardPage";
import { ResidentDashboardPage } from "../pages/resident/ResidentDashboardPage";
import { OrganizationMembersPage } from "../pages/management/OrganizationMembersPage";
import { ProtectedRoute } from "../components/common/ProtectedRoute";
import {
  OwnerPortalNotice,
  PortalAccessRoute,
  PortalDestination,
} from "../components/common/PortalRouting";
import { useAuth } from "../contexts/AuthContext";

export function AppRoutes() {
  const { isAuthenticated, token, user, sessionError, refreshUser, logout } = useAuth();

  if (sessionError && token && !user) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-surface-50 p-6">
        <section className="w-full max-w-md rounded-xl border border-surface-200 bg-white p-6 text-center shadow-sm">
          <h1 className="text-lg font-semibold text-surface-900">Unable to verify your session</h1>
          <p role="alert" className="mt-2 text-sm text-surface-600">{sessionError}</p>
          <div className="mt-5 flex justify-center gap-3">
            <button type="button" onClick={refreshUser} className="rounded-lg bg-primary-950 px-4 py-2 text-sm font-semibold text-white">
              Try again
            </button>
            <button type="button" onClick={logout} className="rounded-lg border border-surface-300 px-4 py-2 text-sm font-semibold text-surface-700">
              Sign out
            </button>
          </div>
        </section>
      </main>
    );
  }

  return (
    <Routes>
      <Route
        path="/login"
        element={isAuthenticated ? <Navigate to="/portal" replace /> : <LoginPage />}
      />
      <Route
        path="/register"
        element={isAuthenticated ? <Navigate to="/portal" replace /> : <RegisterPage />}
      />
      <Route
        path="/forgot-password"
        element={isAuthenticated ? <Navigate to="/portal" replace /> : <ForgotPasswordPage />}
      />
      <Route
        path="/reset-password"
        element={isAuthenticated ? <Navigate to="/portal" replace /> : <ResetPasswordPage />}
      />
      <Route path="/activate-account" element={<ActivateAccountPage />} />
      <Route path="/accept-invitation" element={<OrganizationInvitationPage />} />

      <Route
        path="/portal"
        element={
          <ProtectedRoute>
            <PortalDestination />
          </ProtectedRoute>
        }
      />

      <Route
        path="/"
        element={
          <ProtectedRoute>
            <PortalAccessRoute portal="management">
              <ManagementLayout />
            </PortalAccessRoute>
          </ProtectedRoute>
        }
      >
        <Route index element={<Navigate to="/portal" replace />} />
        <Route
          path="dashboard"
          element={
            <React.Suspense fallback={<div className="p-6 text-sm text-surface-500">Loading dashboard...</div>}>
              <ManagementDashboardPage />
            </React.Suspense>
          }
        />
        <Route path="estates" element={<EstatesPage />} />
        <Route path="estates/:estateId" element={<EstateDetailPage />} />
        <Route path="properties" element={<PropertiesPage />} />
        <Route path="properties/new" element={<PropertyFormPage />} />
        <Route path="properties/:propertyId/edit" element={<PropertyFormPage />} />
        <Route path="properties/:propertyId" element={<PropertyDetailPage />} />
        <Route path="owners" element={<OwnersPage />} />
        <Route path="owners/new" element={<OwnerFormPage />} />
        <Route path="owners/:ownerId/edit" element={<OwnerFormPage />} />
        <Route path="owners/:ownerId" element={<OwnerDetailPage />} />
        <Route path="management-assignments" element={<ManagementAssignmentsPage />} />
        <Route path="management-assignments/new" element={<ManagementAssignmentFormPage />} />
        <Route path="management-assignments/:assignmentId/edit" element={<ManagementAssignmentFormPage />} />
        <Route path="tenants" element={<TenantsPage />} />
        <Route path="tenants/new" element={<TenantFormPage />} />
        <Route path="tenants/:tenantId/edit" element={<TenantFormPage />} />
        <Route path="tenants/:tenantId" element={<TenantDetailPage />} />
        <Route path="tenancies" element={<TenanciesPage />} />
        <Route path="tenancies/new" element={<TenancyFormPage />} />
        <Route path="tenancies/:tenancyId/edit" element={<TenancyFormPage />} />
        <Route path="tenancies/:tenancyId" element={<TenancyDetailPage />} />
        <Route path="payments" element={<PaymentPages />} />
        <Route path="announcements" element={<ManagementAnnouncementsPage />} />
        <Route path="announcements/new" element={<ManagementAnnouncementFormPage />} />
        <Route path="announcements/:announcementId/edit" element={<ManagementAnnouncementFormPage />} />
        <Route path="team" element={<OrganizationMembersPage />} />
        <Route
          path="reports"
          element={
            <React.Suspense fallback={<div className="p-6 text-sm text-surface-500">Loading dashboard...</div>}>
              <ManagementDashboardPage />
            </React.Suspense>
          }
        />
        <Route path="management/dashboard" element={<Navigate to="/dashboard" replace />} />
        <Route path="management/*" element={<Navigate to="/dashboard" replace />} />
      </Route>

      <Route
        path="/operations"
        element={
          <ProtectedRoute>
            <PortalAccessRoute portal="operations">
              <OperationsLayout />
            </PortalAccessRoute>
          </ProtectedRoute>
        }
      >
        <Route index element={<Navigate to="/operations/dashboard" replace />} />
        <Route path="dashboard" element={<OperationsDashboardPage />} />
        <Route path="*" element={<Navigate to="/operations/dashboard" replace />} />
      </Route>

      <Route
        path="/resident"
        element={
          <ProtectedRoute>
            <PortalAccessRoute portal="resident">
              <ResidentLayout />
            </PortalAccessRoute>
          </ProtectedRoute>
        }
      >
        <Route index element={<Navigate to="/resident/dashboard" replace />} />
        <Route path="dashboard" element={<ResidentDashboardPage />} />
        <Route path="*" element={<Navigate to="/resident/dashboard" replace />} />
      </Route>

      <Route
        path="/owner/dashboard"
        element={
          <ProtectedRoute>
            <PortalAccessRoute portal="owner">
              <OwnerPortalNotice />
            </PortalAccessRoute>
          </ProtectedRoute>
        }
      />
      <Route path="/owner/*" element={<Navigate to="/owner/dashboard" replace />} />
      <Route path="*" element={<Navigate to="/portal" replace />} />
    </Routes>
  );
}
