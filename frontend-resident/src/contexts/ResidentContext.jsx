import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import apiClient from "../api/client";
import { useAuth } from "./AuthContext";

const ResidentContext = createContext(null);

export function ResidentProvider({ children }) {
  const {
    isAuthenticated,
    isResident,
    residentOrganizationId,
    loading: authLoading,
  } = useAuth();
  const [residentProfile, setResidentProfile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;

    if (authLoading) return () => { active = false; };
    if (!isAuthenticated || !isResident || !residentOrganizationId) {
      setResidentProfile(null);
      setError(null);
      setLoading(false);
      return () => { active = false; };
    }

    async function loadResidentProfile() {
      setLoading(true);
      setError(null);
      try {
        const response = await apiClient.get("/resident/me/");
        if (active) setResidentProfile(response.data);
      } catch (requestError) {
        if (active) {
          setResidentProfile(null);
          setError(requestError);
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    loadResidentProfile();
    return () => { active = false; };
  }, [
    authLoading,
    isAuthenticated,
    isResident,
    residentOrganizationId,
    reloadKey,
  ]);

  const retry = useCallback(() => setReloadKey((key) => key + 1), []);
  const value = useMemo(
    () => ({ residentProfile, loading, error, retry }),
    [residentProfile, loading, error, retry],
  );

  return (
    <ResidentContext.Provider value={value}>
      {children}
    </ResidentContext.Provider>
  );
}

export function useResident() {
  const context = useContext(ResidentContext);
  if (!context) throw new Error("useResident must be used within ResidentProvider.");
  return context;
}
