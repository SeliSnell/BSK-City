import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AlertCircle, Building2, CheckCircle2, Lock } from "lucide-react";
import apiClient from "../../api/client";
import { Button } from "../../components/common/Button";
import { Input } from "../../components/common/Input";
import { getApiErrorMessage } from "../../utils/propertyData";

export function ActivateAccountPage() {
  const [searchParams] = useSearchParams();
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
  const [success, setSuccess] = useState(false);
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
          "/auth/tenant-invitation/validate/",
          invitation,
        );
        if (active) {
          setValid(true);
          setEmail(response.data.email);
          setOrganization(response.data.organization_name);
        }
      } catch (validationError) {
        if (active) {
          setError(getApiErrorMessage(validationError, "This invitation link is invalid or expired."));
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
    setSubmitting(true);
    try {
      await apiClient.post("/auth/tenant-invitation/accept/", {
        ...invitation,
        password,
        password_confirm: passwordConfirm,
      });
      setSuccess(true);
    } catch (activationError) {
      setError(getApiErrorMessage(activationError, "Unable to activate your account."));
    } finally {
      setSubmitting(false);
    }
  }

  function proceedToSignIn() {
    localStorage.removeItem("bsk_token");
    localStorage.removeItem("bsk_active_org_id");
    window.location.assign("/login");
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-surface-50 p-4">
      <div className="w-full max-w-md rounded-2xl border border-surface-200 bg-white p-8 shadow-sm">
        <div className="mb-6 text-center">
          <div className="mb-3 inline-flex h-12 w-12 items-center justify-center rounded-xl bg-primary-950 text-accent-400">
            <Building2 className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-bold tracking-tight text-surface-900">
            Activate Resident Account
          </h1>
          <p className="mt-1 text-sm text-surface-500">
            {organization ? `Invitation from ${organization}` : "Set up your resident portal access"}
          </p>
        </div>

        {validating ? (
          <p className="py-8 text-center text-sm text-surface-500">Checking invitation link...</p>
        ) : success ? (
          <div className="space-y-4 text-center">
            <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-600" />
            <p className="font-semibold text-surface-900">Your account is ready</p>
            <p className="text-sm text-surface-600">
              You can now sign in with {email} and your new password.
            </p>
            <Button className="w-full" onClick={proceedToSignIn}>Go to sign in</Button>
          </div>
        ) : !valid ? (
          <div className="space-y-4 text-center">
            <AlertCircle className="mx-auto h-10 w-10 text-rose-600" />
            <p role="alert" className="text-sm text-rose-700">
              {error || "This invitation link is invalid or expired."}
            </p>
            <Link to="/login" className="text-sm font-semibold text-primary-800 hover:underline">
              Return to sign in
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            {error && (
              <div role="alert" className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}
            <p className="text-sm text-surface-600">{email}</p>
            <Input
              label="Create password"
              type="password"
              required
              icon={Lock}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              helperText="Use at least 8 characters."
            />
            <Input
              label="Confirm password"
              type="password"
              required
              icon={Lock}
              value={passwordConfirm}
              onChange={(event) => setPasswordConfirm(event.target.value)}
            />
            <Button type="submit" className="w-full" loading={submitting}>
              Activate account
            </Button>
          </form>
        )}
      </div>
    </div>
  );
}
