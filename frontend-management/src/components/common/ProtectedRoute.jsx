import React from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../../contexts/AuthContext";
import { ShieldAlert, ArrowLeft } from "lucide-react";
import { Button } from "./Button";

export function ProtectedRoute({ children, allowedRoles }) {
  const { user, isAuthenticated, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-surface-50">
        <div className="text-center space-y-3">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-950 mx-auto"></div>
          <p className="text-xs text-surface-500">Verifying authentication session...</p>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    // Preserve current location to redirect back after login
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  // If specific roles are required, check user role or membership
  if (allowedRoles && allowedRoles.length > 0) {
    const isSuperUser = user?.is_superuser;
    const userRole = user?.role;
    const hasOrgRole = user?.memberships?.some(
      (m) => allowedRoles.includes(m.role) && m.status === "ACTIVE"
    );

    const isAuthorized = isSuperUser || allowedRoles.includes(userRole) || hasOrgRole;

    if (!isAuthorized) {
      return (
        <div className="min-h-[60vh] flex items-center justify-center p-6">
          <div className="max-w-md w-full bg-white rounded-2xl border border-surface-200 p-8 text-center space-y-4 shadow-sm">
            <div className="w-12 h-12 rounded-full bg-amber-50 text-amber-600 flex items-center justify-center mx-auto">
              <ShieldAlert className="w-6 h-6" />
            </div>
            <h2 className="text-lg font-bold text-surface-900">Access Restricted</h2>
            <p className="text-xs text-surface-600 leading-relaxed">
              Your account ({user?.email}) does not have the required permissions to view this section. Allowed roles: <strong>{allowedRoles.join(", ")}</strong>.
            </p>
            <div className="pt-2">
              <Button
                variant="outline"
                onClick={() => window.history.back()}
                className="w-full gap-2"
              >
                <ArrowLeft className="w-4 h-4" />
                <span>Go Back</span>
              </Button>
            </div>
          </div>
        </div>
      );
    }
  }

  return children;
}

