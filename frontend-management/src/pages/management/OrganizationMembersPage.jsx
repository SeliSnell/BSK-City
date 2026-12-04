import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Mail, RefreshCw, Shield, UserPlus, Users, X } from "lucide-react";
import apiClient from "../../api/client";
import { useAuth } from "../../contexts/AuthContext";
import { useOrganization } from "../../contexts/OrganizationContext";
import { Button } from "../../components/common/Button";
import { Input } from "../../components/common/Input";
import { getApiErrorMessage } from "../../utils/propertyData";

const staffRoles = [
  ["PROPERTY_MANAGER", "Property Manager"],
  ["FINANCE_OFFICER", "Finance Officer"],
  ["ESTATE_OFFICER", "Estate Officer"],
  ["CONTRACTOR", "Contractor"],
];

const initialForm = {
  email: "",
  first_name: "",
  last_name: "",
  phone_number: "",
  role: "ESTATE_OFFICER",
};

export function OrganizationMembersPage() {
  const { user, isSuperUser } = useAuth();
  const { activeOrg } = useOrganization();
  const [members, setMembers] = useState([]);
  const [form, setForm] = useState(initialForm);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [actionId, setActionId] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const isOrgAdmin =
    isSuperUser ||
    user?.memberships?.some(
      (membership) =>
        membership.organization_id === activeOrg?.id &&
        membership.role === "ORG_ADMIN" &&
        membership.status === "ACTIVE",
    );

  const loadMembers = useCallback(async () => {
    if (!activeOrg?.id || !isOrgAdmin) {
      setMembers([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const response = await apiClient.get(`/organizations/${activeOrg.id}/members/`);
      setMembers(Array.isArray(response.data) ? response.data : []);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, "Unable to load organization members."));
    } finally {
      setLoading(false);
    }
  }, [activeOrg?.id, isOrgAdmin]);

  useEffect(() => {
    loadMembers();
  }, [loadMembers]);

  async function sendInvitation(payload, memberId = "") {
    setError("");
    setSuccess("");
    setActionId(memberId || "new");
    try {
      await apiClient.post(
        `/organizations/${activeOrg.id}/members/invite/`,
        payload,
      );
      setSuccess(`Invitation sent to ${payload.email}. They can set up access from the link in their email.`);
      await loadMembers();
      if (!memberId) setForm(initialForm);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, "Unable to send the team invitation."));
    } finally {
      setActionId("");
    }
  }

  async function cancelInvitation(member) {
    if (!window.confirm(`Cancel the pending invitation for ${member.user_email}?`)) return;
    setError("");
    setSuccess("");
    setActionId(member.id);
    try {
      await apiClient.delete(`/organizations/memberships/${member.id}/`);
      setSuccess(`Invitation for ${member.user_email} was cancelled.`);
      await loadMembers();
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, "Unable to cancel this invitation."));
    } finally {
      setActionId("");
    }
  }

  if (!isOrgAdmin) {
    return (
      <section className="rounded-xl border border-surface-200 bg-white p-6">
        <h1 className="text-lg font-semibold text-surface-900">Organization administrator access required</h1>
        <p className="mt-2 text-sm text-surface-600">Only an organization administrator can invite and manage team members.</p>
        <Link to="/dashboard" className="mt-4 inline-block text-sm font-semibold text-primary-800 hover:underline">Return to dashboard</Link>
      </section>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary-700">Organization setup</p>
        <h1 className="mt-1 text-xl font-bold text-surface-950">Team access</h1>
        <p className="mt-1 text-sm text-surface-500">
          Invite property managers, finance officers, estate officers, and contractors to {activeOrg?.name || "your organization"}. Each invite opens the portal that matches their role.
        </p>
      </div>

      {error && <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}
      {success && <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{success}</p>}

      <section className="rounded-xl border border-surface-200 bg-white shadow-sm">
        <div className="border-b border-surface-100 px-5 py-4">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-surface-900">
            <UserPlus className="h-4 w-4 text-primary-700" /> Invite a team member
          </h2>
        </div>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            sendInvitation(form);
          }}
          className="grid gap-4 p-5 sm:grid-cols-2"
        >
          <Input
            label="Email address"
            type="email"
            autoComplete="email"
            required
            value={form.email}
            onChange={(event) => setForm((current) => ({ ...current, email: event.target.value }))}
          />
          <label className="block space-y-1">
            <span className="block text-xs font-medium text-surface-700">Portal role</span>
            <select
              value={form.role}
              onChange={(event) => setForm((current) => ({ ...current, role: event.target.value }))}
              className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
            >
              {staffRoles.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <Input
            label="First name"
            autoComplete="given-name"
            value={form.first_name}
            onChange={(event) => setForm((current) => ({ ...current, first_name: event.target.value }))}
          />
          <Input
            label="Last name"
            autoComplete="family-name"
            value={form.last_name}
            onChange={(event) => setForm((current) => ({ ...current, last_name: event.target.value }))}
          />
          <Input
            label="Phone number (optional)"
            type="tel"
            autoComplete="tel"
            value={form.phone_number}
            onChange={(event) => setForm((current) => ({ ...current, phone_number: event.target.value }))}
          />
          <div className="flex items-end sm:col-span-2">
            <Button type="submit" loading={submitting || actionId === "new"}>
              <Mail className="h-4 w-4" /> Send invitation
            </Button>
          </div>
        </form>
      </section>

      <section className="overflow-hidden rounded-xl border border-surface-200 bg-white shadow-sm">
        <div className="flex items-center justify-between border-b border-surface-100 px-5 py-4">
          <div>
            <h2 className="flex items-center gap-2 text-sm font-semibold text-surface-900">
              <Users className="h-4 w-4 text-primary-700" /> Organization members
            </h2>
            <p className="mt-1 text-xs text-surface-500">Pending invitations can be resent or cancelled.</p>
          </div>
          <button type="button" onClick={loadMembers} disabled={loading} className="flex h-9 items-center gap-2 rounded-lg border border-surface-200 px-3 text-xs font-semibold text-surface-700 disabled:opacity-50">
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
          </button>
        </div>
        {loading ? (
          <p className="p-5 text-sm text-surface-500">Loading team members...</p>
        ) : members.length ? (
          <ul className="divide-y divide-surface-100">
            {members.map((member) => (
              <li key={member.id} className="flex flex-wrap items-center justify-between gap-4 px-5 py-4">
                <div className="flex min-w-0 items-center gap-3">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary-50 text-primary-700">
                    <Shield className="h-4 w-4" />
                  </span>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-surface-900">{member.user_full_name}</p>
                    <p className="truncate text-xs text-surface-500">{member.user_email}</p>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-xs font-medium text-surface-600">{member.role_display}</span>
                  <span className={`rounded-full px-2.5 py-1 text-[11px] font-semibold ${member.status === "ACTIVE" ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-800"}`}>
                    {member.status_display}
                  </span>
                  {member.status === "PENDING" && (
                    <>
                      <button
                        type="button"
                        disabled={Boolean(actionId)}
                        onClick={() => sendInvitation({ email: member.user_email, role: member.role }, member.id)}
                        className="flex h-9 items-center gap-1.5 rounded-lg border border-surface-200 px-3 text-xs font-semibold text-primary-800 disabled:opacity-50"
                      >
                        <RefreshCw className="h-3.5 w-3.5" /> Resend
                      </button>
                      <button
                        type="button"
                        disabled={Boolean(actionId)}
                        aria-label={`Cancel invitation for ${member.user_email}`}
                        onClick={() => cancelInvitation(member)}
                        className="flex h-9 w-9 items-center justify-center rounded-lg border border-surface-200 text-surface-500 hover:text-rose-700 disabled:opacity-50"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    </>
                  )}
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="p-5 text-sm text-surface-500">There are no organization members to display.</p>
        )}
      </section>
    </div>
  );
}
