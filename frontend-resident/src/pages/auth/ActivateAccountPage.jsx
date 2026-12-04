import React, { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { Building2, LockKeyhole } from "lucide-react";
import apiClient from "../../api/client";

export function ActivateAccountPage() {
  const { search } = useLocation();
  const searchParams = new URLSearchParams(search.replace(/&amp;/gi, "&"));
  const invitation = {
    uid: searchParams.get("uid"),
    membership: searchParams.get("membership"),
    token: searchParams.get("token"),
  };
  const [validating, setValidating] = useState(true);
  const [valid, setValid] = useState(false);
  const [email, setEmail] = useState("");
  const [organization, setOrganization] = useState("");
  const [password, setPassword] = useState("");
  const [passwordConfirm, setPasswordConfirm] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [activated, setActivated] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function validateInvitation() {
      if (!invitation.uid || !invitation.membership || !invitation.token) {
        setError("This invitation link is incomplete.");
        setValidating(false);
        return;
      }
      try {
        const response = await apiClient.post("/auth/tenant-invitation/validate/", invitation);
        if (active) {
          setValid(true);
          setEmail(response.data.email);
          setOrganization(response.data.organization_name);
        }
      } catch (validationError) {
        if (active) setError(validationError.message || "This invitation link is invalid or expired.");
      } finally {
        if (active) setValidating(false);
      }
    }
    validateInvitation();
    return () => { active = false; };
  }, [invitation.uid, invitation.membership, invitation.token]);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await apiClient.post("/auth/tenant-invitation/accept/", {
        ...invitation,
        password,
        password_confirm: passwordConfirm,
      });
      localStorage.removeItem("bsk_token");
      localStorage.removeItem("bsk_active_org_id");
      setActivated(true);
    } catch (activationError) {
      setError(activationError.message || "Unable to activate your account.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-surface-50 px-4 py-10">
      <div className="w-full max-w-md rounded-3xl border border-surface-200 bg-white p-6 shadow-soft sm:p-8">
        <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary-950 text-accent-300">
          <Building2 aria-hidden="true" className="h-6 w-6" />
        </div>
        <h1 className="mt-6 text-2xl font-bold tracking-tight text-surface-950">Activate resident account</h1>
        <p className="mt-2 text-sm text-surface-600">
          {organization ? `${organization} invited you to the resident portal.` : "Set up your resident portal access."}
        </p>

        {validating ? (
          <p className="mt-6 text-sm text-surface-500">Checking invitation link...</p>
        ) : activated ? (
          <div className="mt-6 space-y-4">
            <p role="status" className="rounded-xl border border-accent-200 bg-accent-50 p-4 text-sm text-accent-900">
              Your account is ready. Sign in with {email} and the password you just created.
            </p>
            <a href="/login" className="flex min-h-12 items-center justify-center rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900">
              Go to resident sign in
            </a>
          </div>
        ) : !valid ? (
          <div className="mt-6 space-y-4">
            <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
              {error || "This invitation link is invalid or expired."}
            </p>
            <Link to="/login" className="text-sm font-semibold text-primary-800 hover:underline">
              Return to sign in
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {error && <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}
            <p className="rounded-xl bg-surface-50 px-4 py-3 text-sm font-medium text-surface-700">{email}</p>
            <label className="block space-y-1.5">
              <span className="text-sm font-medium text-surface-700">Create password</span>
              <span className="relative block">
                <LockKeyhole aria-hidden="true" className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" />
                <input
                  autoComplete="new-password"
                  type="password"
                  required
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  className="min-h-12 w-full rounded-xl border border-surface-300 pl-10 pr-3 text-sm outline-none focus:border-primary-600 focus:ring-4 focus:ring-primary-100"
                  placeholder="At least 8 characters"
                />
              </span>
            </label>
            <label className="block space-y-1.5">
              <span className="text-sm font-medium text-surface-700">Confirm password</span>
              <input
                autoComplete="new-password"
                type="password"
                required
                value={passwordConfirm}
                onChange={(event) => setPasswordConfirm(event.target.value)}
                className="min-h-12 w-full rounded-xl border border-surface-300 px-3 text-sm outline-none focus:border-primary-600 focus:ring-4 focus:ring-primary-100"
              />
            </label>
            <button type="submit" disabled={submitting} className="min-h-12 w-full rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900 disabled:opacity-60">
              {submitting ? "Activating..." : "Activate account"}
            </button>
          </form>
        )}
      </div>
    </main>
  );
}
