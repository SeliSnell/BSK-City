import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useAuth } from "./AuthContext";
import apiClient from "../api/client";

const OrganizationContext = createContext(null);

function getErrorMessage(error) {
  const detail = error?.errors?.detail;
  if (Array.isArray(detail)) return detail[0];
  if (typeof detail === "string") return detail;
  return error?.message || "Unable to load or switch organizations.";
}

function getOrganizationList(response) {
  const data = response?.data;
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.results)) return data.results;
  return [];
}

export function OrganizationProvider({ children }) {
  const { user, isAuthenticated } = useAuth();
  const [organizations, setOrganizations] = useState([]);
  const [activeOrg, setActiveOrg] = useState(null);
  const [activeMembership, setActiveMembership] = useState(null);
  const [loading, setLoading] = useState(false);
  const [switching, setSwitching] = useState(false);
  const [error, setError] = useState(null);

  const activateOrganization = useCallback(async (organization) => {
    const response = await apiClient.post("/organizations/memberships/switch/", {
      organization_id: organization.id,
    });
    const selection = response?.data;
    if (!selection?.organization_id || !selection?.organization) {
      throw new Error("The organization switch response was incomplete.");
    }

    localStorage.setItem("bsk_active_org_id", selection.organization_id);
    setActiveOrg(selection.organization);
    setActiveMembership(selection.membership || null);
    return selection;
  }, []);

  useEffect(() => {
    let cancelled = false;

    if (!isAuthenticated || !user) {
      setOrganizations([]);
      setActiveOrg(null);
      setActiveMembership(null);
      setError(null);
      setLoading(false);
      return () => {
        cancelled = true;
      };
    }

    async function loadOrganizations() {
      setLoading(true);
      setError(null);
      try {
        const [organizationResponse, membershipResponse] = await Promise.all([
          apiClient.get("/organizations/"),
          apiClient.get("/organizations/memberships/me/"),
        ]);
        const organizationList = getOrganizationList(organizationResponse);
        const memberships = membershipResponse?.data;

        if (cancelled) return;
        setOrganizations(organizationList);

        const savedOrganizationId = localStorage.getItem("bsk_active_org_id");
        const savedOrganization = organizationList.find(
          (organization) => organization.id === savedOrganizationId
        );
        const defaultMembership = Array.isArray(memberships)
          ? memberships.find((membership) => membership.is_default)
          : null;
        const selectedOrganization =
          savedOrganization ||
          organizationList.find(
            (organization) => organization.id === defaultMembership?.organization_id
          ) ||
          organizationList[0];

        if (selectedOrganization) {
          const response = await apiClient.post("/organizations/memberships/switch/", {
            organization_id: selectedOrganization.id,
          });
          const selection = response?.data;
          if (!selection?.organization_id || !selection?.organization) {
            throw new Error("The organization switch response was incomplete.");
          }
          if (cancelled) return;
          localStorage.setItem("bsk_active_org_id", selection.organization_id);
          setActiveOrg(selection.organization);
          setActiveMembership(selection.membership || null);
        } else {
          localStorage.removeItem("bsk_active_org_id");
          setActiveOrg(null);
          setActiveMembership(null);
        }
      } catch (loadError) {
        if (!cancelled) setError(getErrorMessage(loadError));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    loadOrganizations();
    return () => {
      cancelled = true;
    };
  }, [isAuthenticated, user?.id]);

  const switchOrganization = useCallback(async (organization) => {
    setSwitching(true);
    setError(null);
    try {
      return await activateOrganization(organization);
    } catch (switchError) {
      setError(getErrorMessage(switchError));
      throw switchError;
    } finally {
      setSwitching(false);
    }
  }, [activateOrganization]);

  return (
    <OrganizationContext.Provider
      value={{
        organizations,
        activeOrg,
        activeMembership,
        loading,
        switching,
        error,
        switchOrganization,
      }}
    >
      {children}
    </OrganizationContext.Provider>
  );
}

export function useOrganization() {
  const context = useContext(OrganizationContext);
  if (!context) {
    throw new Error("useOrganization must be used within an OrganizationProvider");
  }
  return context;
}
