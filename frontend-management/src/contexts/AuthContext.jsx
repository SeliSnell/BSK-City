import React, { createContext, useContext, useState, useEffect, useCallback } from "react";
import apiClient from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(() => localStorage.getItem("bsk_token"));
  const [loading, setLoading] = useState(true);
  const [sessionError, setSessionError] = useState("");

  // Re-fetch profile and verify token
  const refreshUser = useCallback(async () => {
    const currentToken = localStorage.getItem("bsk_token");
    if (!currentToken) {
      setUser(null);
      setSessionError("");
      setLoading(false);
      return;
    }

    setSessionError("");
    try {
      // Check token validity and get user profile
      const response = await apiClient.get("/auth/token/verify/");
      if (response.data?.user) {
        setUser(response.data.user);
      } else {
        // Fallback to /auth/me/
        const meResponse = await apiClient.get("/auth/me/");
        setUser(meResponse.data);
      }
    } catch (err) {
      setUser(null);
      if (err?.status === 401) {
        localStorage.removeItem("bsk_token");
        localStorage.removeItem("bsk_active_org_id");
        setToken(null);
      } else {
        setSessionError(err?.message || "Unable to verify your sign-in session.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (window.location.pathname === "/activate-account") {
      setLoading(false);
      return;
    }
    refreshUser();
  }, [refreshUser]);

  // Listen for unauthorized 401 events dispatched by Axios interceptor
  useEffect(() => {
    const handleUnauthorized = () => {
      localStorage.removeItem("bsk_token");
      localStorage.removeItem("bsk_active_org_id");
      setToken(null);
      setUser(null);
      setSessionError("");
    };

    window.addEventListener("bsk:unauthorized", handleUnauthorized);
    return () => window.removeEventListener("bsk:unauthorized", handleUnauthorized);
  }, []);

  const login = (authToken, userData) => {
    localStorage.setItem("bsk_token", authToken);
    setToken(authToken);
    setUser(userData);
    setSessionError("");
  };

  const logout = async () => {
    try {
      if (token) {
        await apiClient.post("/auth/logout/").catch(() => {});
      }
    } finally {
      localStorage.removeItem("bsk_token");
      localStorage.removeItem("bsk_active_org_id");
      setToken(null);
      setUser(null);
    }
  };

  const updateUser = (updatedFields) => {
    setUser((prev) => (prev ? { ...prev, ...updatedFields } : null));
  };

  // Role checking helpers
  const isSuperUser = Boolean(user?.is_superuser);

  const hasRole = (role) => {
    if (isSuperUser) return true;
    if (user?.role === role) return true;
    return user?.memberships?.some(
      (m) => m.role === role && m.status === "ACTIVE"
    );
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        sessionError,
        isAuthenticated: !!token && !!user,
        isSuperUser,
        hasRole,
        login,
        logout,
        updateUser,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
