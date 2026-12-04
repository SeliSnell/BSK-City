import React, { useState } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../../contexts/AuthContext";
import { useOrganization } from "../../contexts/OrganizationContext";
import { getPrimaryPortal, PORTAL_PATHS, PORTAL_ROLES } from "../../utils/portals";
import { Button } from "./Button";
import { Input } from "./Input";
import { Building2 } from "lucide-react";
import apiClient from "../../api/client";

function PortalLoading() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-surface-50">
      <div className="text-center space-y-3">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-950 mx-auto" />
        <p className="text-xs text-surface-500">Loading your organization workspace...</p>
      </div>
    </div>
  );
}

export function OperationsPortalRedirect() {
  const operationsUrl =
    import.meta.env.VITE_OPERATIONS_PORTAL_URL ||
    `${window.location.protocol}//${window.location.hostname}:5174/login`;
  return (
    <PortalHandoff
      title="Your account uses the Operations Portal"
      description="Sign in there with the same email and password. Each portal keeps its own sign-in session."
      url={operationsUrl}
      label="Open Operations Portal"
    />
  );
}

function ResidentPortalRedirect() {
  const residentUrl =
    import.meta.env.VITE_RESIDENT_PORTAL_URL ||
    `${window.location.protocol}//${window.location.hostname}:5175/login`;
  return (
    <PortalHandoff
      title="Your account uses the Resident Portal"
      description="Sign in there with the email linked to your resident account. Each portal keeps its own sign-in session."
      url={residentUrl}
      label="Open Resident Portal"
    />
  );
}

function PortalHandoff({ title, description, url, label }) {
  const { logout } = useAuth();
  return (
    <main className="min-h-screen flex items-center justify-center bg-surface-50 p-6">
      <section className="w-full max-w-md rounded-xl border border-surface-200 bg-white p-6 text-center shadow-sm">
        <h1 className="text-lg font-semibold text-surface-900">{title}</h1>
        <p className="mt-2 text-sm text-surface-600">{description}</p>
        <a href={url} className="mt-5 inline-flex min-h-11 items-center justify-center rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white">
          {label}
        </a>
        <div>
          <button type="button" onClick={logout} className="mt-4 text-sm font-medium text-surface-500 hover:text-surface-800">
            Sign out of this portal
          </button>
        </div>
      </section>
    </main>
  );
}

function OrganizationWorkspaceSetup({ error }) {
  const { switchOrganization } = useOrganization();
  const [organizationName, setOrganizationName] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [creationError, setCreationError] = useState(null);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setCreationError(null);
    setSubmitting(true);
    try {
      const response = await apiClient.post("/organizations/", {
        name: organizationName,
      });
      if (!response?.data?.id) {
        throw new Error("The organization was created without a valid workspace response.");
      }
      await switchOrganization(response.data);
    } catch (requestError) {
      const nameError = requestError?.errors?.name;
      setCreationError(
        (Array.isArray(nameError) ? nameError[0] : nameError) ||
          requestError?.message ||
          "Unable to create the organization workspace."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-surface-50 p-6">
      <div className="w-full max-w-md rounded-xl border border-surface-200 bg-white p-6 shadow-sm">
        <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-primary-950 text-accent-400">
          <Building2 className="h-5 w-5" />
        </div>
        <h1 className="text-lg font-semibold text-surface-900">
          Create your organization workspace
        </h1>
        <p className="mt-2 text-sm text-surface-600">
          Your account is not linked to an active organization. Create a workspace to continue;
          you will become its organization administrator.
        </p>
        {error && (
          <p role="alert" className="mt-3 text-sm text-rose-700">
            {error}
          </p>
        )}
        {creationError && (
          <p role="alert" className="mt-3 text-sm text-rose-700">
            {creationError}
          </p>
        )}
        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <Input
            label="Organization Name"
            required
            value={organizationName}
            onChange={(event) => setOrganizationName(event.target.value)}
            placeholder="Kwame Mensah Properties"
          />
          <Button type="submit" loading={submitting} className="w-full">
            Create Workspace
          </Button>
        </form>
      </div>
    </div>
  );
}

export function PortalDestination() {
  const { user, logout } = useAuth();
  const { activeMembership, activeOrg, loading, error } = useOrganization();

  if (loading) {
    return <PortalLoading />;
  }

  const portal = user?.is_superuser ? "management" : getPrimaryPortal(activeMembership?.role);
  if (portal && (activeOrg || user?.is_superuser)) {
    if (portal === "operations") {
      return <OperationsPortalRedirect />;
    }
    if (portal === "resident") {
      return <ResidentPortalRedirect />;
    }
    if (portal === "owner") {
      return <Navigate to={PORTAL_PATHS[portal]} replace />;
    }
    return <Navigate to={PORTAL_PATHS[portal]} replace />;
  }

  if (!activeOrg) {
    if (error) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-surface-50 p-6">
          <div className="w-full max-w-md rounded-xl border border-rose-200 bg-white p-6 text-center shadow-sm">
            <h1 className="text-lg font-semibold text-surface-900">Unable to load your organization</h1>
            <p role="alert" className="mt-2 text-sm text-rose-700">{error}</p>
            <button type="button" onClick={() => window.location.reload()} className="mt-5 rounded-lg bg-primary-950 px-4 py-2 text-sm font-medium text-white">
              Try again
            </button>
          </div>
        </div>
      );
    }
    return <OrganizationWorkspaceSetup error={error} />;
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-surface-50 p-6">
      <div className="max-w-md rounded-xl border border-surface-200 bg-white p-6 text-center shadow-sm">
        <h1 className="text-lg font-semibold text-surface-900">No portal assigned</h1>
        <p className="mt-2 text-sm text-surface-600">
          Your active organization membership does not have a supported portal role. Contact an
          organization administrator.
        </p>
        {error && <p role="alert" className="mt-3 text-sm text-rose-700">{error}</p>}
        <button
          type="button"
          onClick={logout}
          className="mt-5 rounded-lg bg-primary-950 px-4 py-2 text-sm font-medium text-white hover:bg-primary-900"
        >
          Sign out
        </button>
      </div>
    </div>
  );
}

export function PortalAccessRoute({ portal, children }) {
  const { user } = useAuth();
  const { activeMembership, loading } = useOrganization();

  if (loading) {
    return <PortalLoading />;
  }

  const allowedRoles = PORTAL_ROLES[portal] || [];
  const allowed =
    user?.is_superuser ||
    allowedRoles.includes(activeMembership?.role);

  if (!allowed) {
    return <Navigate to="/portal" replace />;
  }

  return children;
}

export function OwnerPortalNotice() {
  const { logout } = useAuth();

  return (
    <div className="min-h-screen flex items-center justify-center bg-surface-50 p-6">
      <div className="max-w-md rounded-xl border border-surface-200 bg-white p-6 text-center shadow-sm">
        <h1 className="text-lg font-semibold text-surface-900">Owner portal</h1>
        <p className="mt-2 text-sm text-surface-600">
          Your account is routed to the owner experience. Owner-facing property and financial
          views are planned for a later project phase.
        </p>
        <button
          type="button"
          onClick={logout}
          className="mt-5 rounded-lg bg-primary-950 px-4 py-2 text-sm font-medium text-white hover:bg-primary-900"
        >
          Sign out
        </button>
      </div>
    </div>
  );
}
