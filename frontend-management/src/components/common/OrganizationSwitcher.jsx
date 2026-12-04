import React from "react";
import { useOrganization } from "../../contexts/OrganizationContext";

export function OrganizationSwitcher({ className = "" }) {
  const {
    organizations,
    activeOrg,
    loading,
    switching,
    error,
    switchOrganization,
  } = useOrganization();

  const handleChange = async (event) => {
    const organization = organizations.find((item) => item.id === event.target.value);
    if (!organization || organization.id === activeOrg?.id) return;

    try {
      await switchOrganization(organization);
    } catch (switchError) {
      console.error("Failed to switch organization:", switchError);
    }
  };

  return (
    <div className={className}>
      <label className="block text-[11px] font-medium text-surface-400 mb-1">
        Active Organization
      </label>
      <select
        value={activeOrg?.id || ""}
        onChange={handleChange}
        disabled={loading || switching || organizations.length === 0}
        aria-label="Active organization"
        className="w-full bg-primary-900/80 border border-primary-800 rounded-md px-2.5 py-1.5 text-xs text-white focus:outline-none focus:ring-1 focus:ring-accent-400 disabled:opacity-60"
      >
        {organizations.length > 0 ? (
          organizations.map((organization) => (
            <option key={organization.id} value={organization.id}>
              {organization.name}
            </option>
          ))
        ) : (
          <option value="">{loading ? "Loading organizations..." : "No organizations"}</option>
        )}
      </select>
      {error && (
        <p role="alert" className="mt-1 text-[10px] text-rose-300">
          {error}
        </p>
      )}
    </div>
  );
}
