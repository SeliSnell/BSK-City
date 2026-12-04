import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import apiClient from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(() => localStorage.getItem("bsk_token"));
  const [loading, setLoading] = useState(true);
  const [sessionError, setSessionError] = useState("");

  const clearSession = useCallback(() => {
    localStorage.removeItem("bsk_token");
    localStorage.removeItem("bsk_active_org_id");
    setToken(null);
    setUser(null);
    setSessionError("");
  }, []);

  const refreshSession = useCallback(async () => {
    const storedToken = localStorage.getItem("bsk_token");
    if (!storedToken) {
      setLoading(false);
      setUser(null);
      return;
    }

    setLoading(true);
    setSessionError("");
    try {
      const response = await apiClient.get("/auth/me/");
      setUser(response.data);
      setToken(storedToken);
    } catch (error) {
      if (error?.status === 401) {
        clearSession();
      } else {
        setSessionError(error?.message || "Unable to verify your Operations Portal session.");
      }
    } finally {
      setLoading(false);
    }
  }, [clearSession]);

  useEffect(() => {
    refreshSession();
  }, [refreshSession, token]);

  useEffect(() => {
    window.addEventListener("bsk:unauthorized", clearSession);
    return () => window.removeEventListener("bsk:unauthorized", clearSession);
  }, [clearSession]);

  const establishSession = useCallback((authToken, userData) => {
    localStorage.setItem("bsk_token", authToken);
    setToken(authToken);
    setUser(userData);
    setSessionError("");
  }, []);

  const login = useCallback(async (email, password) => {
    const response = await apiClient.post("/auth/login/", {
      email,
      password,
      portal: "operations",
    });
    const data = response.data;
    if (!data?.token || !data?.user) throw new Error("Sign-in response was incomplete.");
    establishSession(data.token, data.user);
    return data.user;
  }, [establishSession]);

  const logout = useCallback(async () => {
    try {
      if (token) await apiClient.post("/auth/logout/");
    } finally {
      clearSession();
    }
  }, [clearSession, token]);

  const memberships = user?.memberships || [];
  const isOperationsUser =
    Boolean(user?.is_superuser) ||
    memberships.some(
      (membership) =>
        membership.status === "ACTIVE" &&
        ["SUPER_ADMIN", "ORG_ADMIN", "PROPERTY_MANAGER", "ESTATE_OFFICER", "CONTRACTOR"].includes(membership.role),
    );

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        sessionError,
        isAuthenticated: Boolean(token && user),
        isOperationsUser,
        login,
        establishSession,
        logout,
        refreshSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider.");
  return context;
}
