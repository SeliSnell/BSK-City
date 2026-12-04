import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import apiClient from "../api/client";

const AuthContext = createContext(null);

function clearStoredSession() {
  localStorage.removeItem("bsk_token");
  localStorage.removeItem("bsk_active_org_id");
}

function getResidentMembership(user, preferredOrganizationId) {
  const memberships = (user?.memberships || []).filter(
    (membership) => membership.role === "TENANT" && membership.status === "ACTIVE",
  );
  return (
    memberships.find(
      (membership) => membership.organization_id === preferredOrganizationId,
    ) ||
    memberships.find((membership) => membership.is_default) ||
    memberships[0] ||
    null
  );
}

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem("bsk_token"));
  const [residentOrganizationId, setResidentOrganizationId] = useState(
    () => localStorage.getItem("bsk_active_org_id"),
  );
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sessionError, setSessionError] = useState("");

  const clearSession = useCallback(() => {
    clearStoredSession();
    setToken(null);
    setResidentOrganizationId(null);
    setUser(null);
  }, []);

  useEffect(() => {
    const handleUnauthorized = () => clearSession();
    window.addEventListener("bsk:unauthorized", handleUnauthorized);
    return () => window.removeEventListener("bsk:unauthorized", handleUnauthorized);
  }, [clearSession]);

  useEffect(() => {
    let active = true;
    async function loadSession() {
      if (window.location.pathname === "/activate-account" || !token) {
        setLoading(false);
        return;
      }
      try {
        const response = await apiClient.get("/auth/me/");
        if (active) {
          const currentUser = response.data;
          const membership = getResidentMembership(
            currentUser,
            localStorage.getItem("bsk_active_org_id"),
          );
          if (membership) {
            localStorage.setItem("bsk_active_org_id", membership.organization_id);
            setResidentOrganizationId(membership.organization_id);
          } else {
            localStorage.removeItem("bsk_active_org_id");
            setResidentOrganizationId(null);
          }
          setUser(currentUser);
        }
      } catch (error) {
        if (!active) return;
        if (error.status === 401) {
          clearSession();
        } else {
          setSessionError(error.message || "Unable to verify your resident session.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    loadSession();
    return () => { active = false; };
  }, [clearSession, token]);

  const login = useCallback(async (email, password) => {
    const response = await apiClient.post("/auth/login/", {
      email,
      password,
      portal: "resident",
    });
    const data = response.data;
    if (!data?.token || !data?.user) {
      throw new Error("The sign-in response did not include an active user session.");
    }
    localStorage.setItem("bsk_token", data.token);
    const tenantMembership = getResidentMembership(data.user);
    if (tenantMembership) {
      localStorage.setItem("bsk_active_org_id", tenantMembership.organization_id);
      setResidentOrganizationId(tenantMembership.organization_id);
    } else {
      localStorage.removeItem("bsk_active_org_id");
      setResidentOrganizationId(null);
    }
    setToken(data.token);
    setUser(data.user);
    setSessionError("");
    return data.user;
  }, []);

  const updateProfile = useCallback(async (profile) => {
    const response = await apiClient.patch("/auth/me/", profile);
    if (!response?.data) {
      throw new Error("The profile update response was incomplete.");
    }
    setUser(response.data);
    return response.data;
  }, []);

  const changePassword = useCallback(async (passwordData) => {
    const response = await apiClient.post("/auth/change-password/", passwordData);
    const newToken = response?.data?.token;
    if (!newToken) {
      throw new Error("The password-change response did not include a new session token.");
    }
    localStorage.setItem("bsk_token", newToken);
    setToken(newToken);
  }, []);

  const logout = useCallback(async () => {
    try {
      if (token) await apiClient.post("/auth/logout/");
    } finally {
      clearSession();
    }
  }, [clearSession, token]);

  const value = useMemo(
    () => ({
      user,
      token,
      residentOrganizationId,
      loading,
      sessionError,
      isAuthenticated: Boolean(token && user),
      isResident: Boolean(getResidentMembership(user, residentOrganizationId)),
      login,
      updateProfile,
      changePassword,
      logout,
    }),
    [
      user,
      token,
      residentOrganizationId,
      loading,
      sessionError,
      login,
      updateProfile,
      changePassword,
      logout,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider.");
  return context;
}
