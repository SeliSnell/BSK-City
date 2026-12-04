import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import apiClient from "../api/client";
import { useAuth } from "./AuthContext";

const OrganizationContext = createContext(null);

export function OrganizationProvider({ children }) {
  const { isAuthenticated, user } = useAuth();
  const [organizations, setOrganizations] = useState([]);
  const [activeOrg, setActiveOrg] = useState(null);
  const [activeMembership, setActiveMembership] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    if (!isAuthenticated || !user) {
      setOrganizations([]);
      setActiveOrg(null);
      setActiveMembership(null);
      setLoading(false);
      setError("");
      return () => {
        cancelled = true;
      };
    }

    async function loadOrganizations() {
      setLoading(true);
      setError("");
      setActiveOrg(null);
      setActiveMembership(null);
      try {
        const [organizationResponse, membershipResponse] = await Promise.all([
          apiClient.get("/organizations/"),
          apiClient.get("/organizations/memberships/me/"),
        ]);
        const listData = organizationResponse?.data;
        const organizationList = Array.isArray(listData)
          ? listData
          : listData?.results || [];
        const memberships = membershipResponse?.data || [];
        if (cancelled) return;
        setOrganizations(organizationList);

        const operationsMembership = memberships.find(
          (membership) =>
            membership.status === "ACTIVE" &&
            ["ORG_ADMIN", "PROPERTY_MANAGER", "ESTATE_OFFICER", "CONTRACTOR", "SUPER_ADMIN"].includes(membership.role),
        );
        const savedId = localStorage.getItem("bsk_active_org_id");
        const selected =
          organizationList.find((organization) => organization.id === savedId) ||
          organizationList.find(
            (organization) => organization.id === operationsMembership?.organization_id,
          ) ||
          organizationList[0];

        if (selected) {
          const response = await apiClient.post("/organizations/memberships/switch/", {
            organization_id: selected.id,
          });
          if (!cancelled) {
            localStorage.setItem("bsk_active_org_id", response.data.organization_id);
            setActiveOrg(response.data.organization);
            setActiveMembership(response.data.membership);
          }
        }
      } catch (loadError) {
        if (!cancelled) setError(loadError?.message || "Unable to load your organization.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    loadOrganizations();
    return () => {
      cancelled = true;
    };
  }, [isAuthenticated, user?.id, reloadKey]);

  const switchOrganization = useCallback(async (organization) => {
    setError("");
    try {
      const response = await apiClient.post("/organizations/memberships/switch/", {
        organization_id: organization.id,
      });
      localStorage.setItem("bsk_active_org_id", response.data.organization_id);
      setActiveOrg(response.data.organization);
      setActiveMembership(response.data.membership);
      return response.data;
    } catch (switchError) {
      setError(switchError?.message || "Unable to switch organization.");
      throw switchError;
    }
  }, []);

  const retry = useCallback(() => setReloadKey((key) => key + 1), []);

  return (
    <OrganizationContext.Provider
      value={{
        organizations,
        activeOrg,
        activeMembership,
        loading,
        error,
        switchOrganization,
        retry,
      }}
    >
      {children}
    </OrganizationContext.Provider>
  );
}

export function useOrganization() {
  const context = useContext(OrganizationContext);
  if (!context) throw new Error("useOrganization must be used within OrganizationProvider.");
  return context;
}
