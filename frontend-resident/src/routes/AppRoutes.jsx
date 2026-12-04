import React from "react";
import { Link, Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { ResidentLayout } from "../components/layout/ResidentLayout";
import { ResidentNotificationPage } from "../pages/ResidentNotificationPage";
import { ActivateAccountPage } from "../pages/auth/ActivateAccountPage";
import { LoginPage } from "../pages/auth/LoginPage";
import {
  ResidentDashboardPage,
  ResidentAnnouncementsPage,
  ResidentDocumentsPage,
  ResidentMaintenancePage,
  ResidentPaymentsPage,
  ResidentProfilePage,
  ResidentTenancyPage,
} from "../pages/ResidentPages";
import {
  ResidentForgotPasswordPage,
  ResidentResetPasswordPage,
} from "../pages/auth/ResidentPasswordPages";
import { useAuth } from "../contexts/AuthContext";
import { useResident } from "../contexts/ResidentContext";

function PortalLoading() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-surface-50 p-6">
      <p className="text-sm text-surface-500">Loading your resident portal...</p>
    </main>
  );
}

function AccessDeniedPage({ message }) {
  const { isAuthenticated, logout } = useAuth();

  return (
    <main className="flex min-h-screen items-center justify-center bg-surface-50 p-6">
      <section className="w-full max-w-lg rounded-2xl border border-surface-200 bg-white p-6 text-center shadow-soft sm:p-8">
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary-700">
          Resident portal
        </p>
        <h1 className="mt-3 text-xl font-bold text-surface-950">Resident access required</h1>
        <p className="mt-3 text-sm leading-6 text-surface-600">
          {message || "This portal is available only to residents with an active tenant account and linked tenant profile."}
        </p>
        <div className="mt-6 flex flex-col justify-center gap-3 sm:flex-row">
          {isAuthenticated ? (
            <button
              type="button"
              onClick={logout}
              className="min-h-11 rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900"
            >
              Sign out
            </button>
          ) : (
            <Link
              to="/login"
              className="inline-flex min-h-11 items-center justify-center rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900"
            >
              Sign in as a resident
            </Link>
          )}
        </div>
      </section>
    </main>
  );
}

function ResidentContextError({ error, retry }) {
  return (
    <main className="flex min-h-screen items-center justify-center bg-surface-50 p-6">
      <section className="w-full max-w-lg rounded-2xl border border-surface-200 bg-white p-6 text-center shadow-soft">
        <h1 className="text-lg font-bold text-surface-950">Unable to verify your resident profile</h1>
        <p role="alert" className="mt-3 text-sm text-surface-600">
          {error?.message || "The resident service could not be reached. Please try again."}
        </p>
        <button
          type="button"
          onClick={retry}
          className="mt-5 min-h-11 rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900"
        >
          Try again
        </button>
      </section>
    </main>
  );
}

function ResidentRoute() {
  const location = useLocation();
  const { isAuthenticated, isResident, loading: authLoading } = useAuth();
  const { residentProfile, loading, error, retry } = useResident();

  if (authLoading) return <PortalLoading />;
  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }
  if (!isResident) return <Navigate to="/access-denied" replace />;
  if (loading || !residentProfile && !error) return <PortalLoading />;
  if (error?.status === 403) return <AccessDeniedPage message={error.message} />;
  if (error) return <ResidentContextError error={error} retry={retry} />;
  if (!residentProfile.tenants?.length) {
    return (
      <AccessDeniedPage message="There is no tenant profile linked to this account. Contact your property manager for help." />
    );
  }

  return <Outlet />;
}

function GuestRoute({ children }) {
  const { isAuthenticated, isResident, loading } = useAuth();
  if (loading) return <PortalLoading />;
  if (isAuthenticated) {
    return <Navigate to={isResident ? "/dashboard" : "/access-denied"} replace />;
  }
  return children;
}

export function AppRoutes() {
  const { loading, sessionError } = useAuth();

  if (loading) return <PortalLoading />;

  return (
    <>
      {sessionError && (
        <p role="alert" className="fixed inset-x-4 top-4 z-[60] mx-auto max-w-xl rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900 shadow-soft">
          {sessionError}
        </p>
      )}
      <Routes>
        <Route path="/login" element={<GuestRoute><LoginPage /></GuestRoute>} />
        <Route
          path="/forgot-password"
          element={<GuestRoute><ResidentForgotPasswordPage /></GuestRoute>}
        />
        <Route
          path="/reset-password"
          element={<GuestRoute><ResidentResetPasswordPage /></GuestRoute>}
        />
        <Route path="/activate-account" element={<ActivateAccountPage />} />
        <Route path="/access-denied" element={<AccessDeniedPage />} />
        <Route element={<ResidentRoute />}>
          <Route path="/" element={<ResidentLayout />}>
            <Route index element={<Navigate to="/dashboard" replace />} />
            <Route path="dashboard" element={<ResidentDashboardPage />} />
            <Route path="tenancy" element={<ResidentTenancyPage />} />
            <Route path="payments" element={<ResidentPaymentsPage />} />
            <Route path="maintenance" element={<ResidentMaintenancePage />} />
            <Route path="notifications" element={<ResidentNotificationPage />} />
            <Route path="announcements" element={<ResidentAnnouncementsPage />} />
            <Route path="documents" element={<ResidentDocumentsPage />} />
            <Route path="profile" element={<ResidentProfilePage />} />
          </Route>
        </Route>
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </>
  );
}
