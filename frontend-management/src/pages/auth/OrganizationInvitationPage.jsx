import React, { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Building2 } from "lucide-react";
import apiClient from "../../api/client";
import { Button } from "../../components/common/Button";
import { useAuth } from "../../contexts/AuthContext";
import { getApiErrorMessage } from "../../utils/propertyData";

export function OrganizationInvitationPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { login } = useAuth();
  const invitation = {
    uid: searchParams.get("uid"),
    membership: searchParams.get("membership"),
    token: searchParams.get("token"),
  };
  const [validating, setValidating] = useState(true);
  const [details, setDetails] = useState(null);
  const [password, setPassword] = useState("");
  const [passwordConfirm, setPasswordConfirm] = useState("");
  const [submitting, setSubmitting] = useState(false);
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
        const response = await apiClient.post(
          "/auth/organization-invitation/validate/",
          invitation,
        );
        if (active) setDetails(response.data);
      } catch (validationError) {
        if (active) {
          setError(getApiErrorMessage(validationError, "This invitation is invalid or has expired."));
        }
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
    if (details?.requires_password && password !== passwordConfirm) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      const response = await apiClient.post("/auth/organization-invitation/accept/", {
        ...invitation,
        ...(details?.requires_password
          ? { password, password_confirm: passwordConfirm }
          : {}),
      });
      if (!response.data?.token || !response.data?.user) {
        throw new Error("The invitation response did not include a valid Management session.");
      }
      login(response.data.token, response.data.user);
      navigate("/portal", { replace: true });
    } catch (acceptError) {
      setError(getApiErrorMessage(acceptError, "Unable to accept this invitation."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-surface-50 px-4 py-10">
      <section className="w-full max-w-md rounded-2xl border border-surface-200 bg-white p-6 shadow-soft sm:p-8">
        <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-primary-950 text-accent-300">
          <Building2 aria-hidden="true" className="h-6 w-6" />
        </div>
        <h1 className="mt-6 text-2xl font-bold tracking-tight text-surface-950">Join your organization</h1>
        <p className="mt-2 text-sm leading-6 text-surface-600">
          {details
            ? `${details.organization_name} invited you as ${details.role_display}.`
            : "Use your invitation to set up Management Portal access."}
        </p>
        {validating ? (
          <p className="mt-6 text-sm text-surface-500">Checking your invitation...</p>
        ) : details ? (
          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {error && <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}
            <p className="rounded-lg bg-surface-50 px-3 py-2 text-sm text-surface-700">{details.email}</p>
            {details.requires_password ? (
              <>
                <p className="text-sm text-surface-600">Create a password to activate your account.</p>
                <label className="block space-y-1.5">
                  <span className="text-sm font-medium text-surface-700">Create password</span>
                  <input
                    autoComplete="new-password"
                    type="password"
                    required
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
                  />
                </label>
                <label className="block space-y-1.5">
                  <span className="text-sm font-medium text-surface-700">Confirm password</span>
                  <input
                    autoComplete="new-password"
                    type="password"
                    required
                    value={passwordConfirm}
                    onChange={(event) => setPasswordConfirm(event.target.value)}
                    className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
                  />
                </label>
              </>
            ) : (
              <p className="text-sm text-surface-600">
                This email already has a BSK City account. Accepting adds this organization without changing your password.
              </p>
            )}
            <Button type="submit" loading={submitting} className="w-full">
              Accept invitation &amp; continue
            </Button>
          </form>
        ) : (
          <div className="mt-6 space-y-4">
            <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
              {error || "This invitation is invalid or has expired."}
            </p>
            <Link to="/login" className="text-sm font-semibold text-primary-800 hover:underline">Go to sign in</Link>
          </div>
        )}
      </section>
    </main>
  );
}
