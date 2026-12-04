import React, { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Building2, LockKeyhole, Mail } from "lucide-react";
import apiClient from "../api/client";
import { useAuth } from "../contexts/AuthContext";

function AuthPage({ title, description, children }) {
  return (
    <main className="flex min-h-screen items-center justify-center bg-surface-50 px-4 py-10">
      <section className="w-full max-w-md rounded-2xl border border-surface-200 bg-white p-6 shadow-soft sm:p-8">
        <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-primary-950 text-accent-300">
          <Building2 aria-hidden="true" className="h-6 w-6" />
        </div>
        <h1 className="mt-6 text-2xl font-bold tracking-tight text-surface-950">{title}</h1>
        <p className="mt-2 text-sm leading-6 text-surface-600">{description}</p>
        {children}
      </section>
    </main>
  );
}

function ErrorMessage({ children }) {
  if (!children) return null;
  return (
    <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
      {children}
    </p>
  );
}

function errorMessage(error, fallback) {
  const fieldError = Object.values(error?.errors || {})
    .flat(Infinity)
    .find((value) => typeof value === "string");
  return fieldError || error?.message || fallback;
}

export function OperationsForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await apiClient.post("/auth/password-reset/", { email, portal: "operations" });
      setSubmitted(true);
    } catch (requestError) {
      setError(errorMessage(requestError, "Unable to request a password reset."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthPage
      title="Reset your password"
      description="We’ll send a secure reset link if an account exists for that email."
    >
      {submitted ? (
        <div className="mt-6 space-y-4">
          <p role="status" className="rounded-xl border border-accent-200 bg-accent-50 p-4 text-sm text-accent-950">
            If an account is associated with {email}, a reset link has been sent.
          </p>
          <Link to="/login" className="text-sm font-semibold text-primary-800 hover:underline">Back to sign in</Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <ErrorMessage>{error}</ErrorMessage>
          <label className="block space-y-1.5">
            <span className="text-sm font-medium text-surface-700">Email address</span>
            <span className="relative block">
              <Mail aria-hidden="true" className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" />
              <input
                autoComplete="email"
                type="email"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                className="min-h-11 w-full rounded-lg border border-surface-300 pl-10 pr-3 text-sm outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
              />
            </span>
          </label>
          <button type="submit" disabled={submitting} className="min-h-11 w-full rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white disabled:opacity-60">
            {submitting ? "Sending..." : "Send reset link"}
          </button>
          <Link to="/login" className="text-sm font-medium text-surface-600 hover:text-primary-800">Back to sign in</Link>
        </form>
      )}
    </AuthPage>
  );
}

export function OperationsResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const uid = searchParams.get("uid");
  const token = searchParams.get("token");
  const [validating, setValidating] = useState(true);
  const [valid, setValid] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [passwordConfirm, setPasswordConfirm] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [reset, setReset] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function validateToken() {
      if (!uid || !token) {
        setError("This password reset link is incomplete.");
        setValidating(false);
        return;
      }
      try {
        const response = await apiClient.post("/auth/password-reset/validate-token/", { uid, token });
        if (active) {
          setValid(true);
          setEmail(response.data.email);
        }
      } catch (validationError) {
        if (active) setError(errorMessage(validationError, "This reset link is invalid or expired."));
      } finally {
        if (active) setValidating(false);
      }
    }
    validateToken();
    return () => { active = false; };
  }, [uid, token]);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (password !== passwordConfirm) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await apiClient.post("/auth/password-reset/confirm/", {
        uid,
        token,
        new_password: password,
        new_password_confirm: passwordConfirm,
      });
      setReset(true);
    } catch (resetError) {
      setError(errorMessage(resetError, "Unable to reset your password."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthPage
      title="Choose a new password"
      description={email ? `Resetting password for ${email}` : "Set a new password for your Operations account."}
    >
      {validating ? (
        <p className="mt-6 text-sm text-surface-500">Checking reset link...</p>
      ) : reset ? (
        <div className="mt-6 space-y-4">
          <p role="status" className="rounded-xl border border-accent-200 bg-accent-50 p-4 text-sm text-accent-950">
            Your password was changed. Sign in again with your new password.
          </p>
          <Link to="/login" className="flex min-h-11 items-center justify-center rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white">Go to sign in</Link>
        </div>
      ) : !valid ? (
        <div className="mt-6 space-y-4">
          <ErrorMessage>{error || "This reset link is invalid or expired."}</ErrorMessage>
          <Link to="/forgot-password" className="text-sm font-semibold text-primary-800 hover:underline">Request another link</Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <ErrorMessage>{error}</ErrorMessage>
          <label className="block space-y-1.5">
            <span className="text-sm font-medium text-surface-700">New password</span>
            <span className="relative block">
              <LockKeyhole aria-hidden="true" className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" />
              <input
                autoComplete="new-password"
                type="password"
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className="min-h-11 w-full rounded-lg border border-surface-300 pl-10 pr-3 text-sm outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
              />
            </span>
          </label>
          <label className="block space-y-1.5">
            <span className="text-sm font-medium text-surface-700">Confirm new password</span>
            <input
              autoComplete="new-password"
              type="password"
              required
              value={passwordConfirm}
              onChange={(event) => setPasswordConfirm(event.target.value)}
              className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
            />
          </label>
          <button type="submit" disabled={submitting} className="min-h-11 w-full rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white disabled:opacity-60">
            {submitting ? "Saving..." : "Save new password"}
          </button>
        </form>
      )}
    </AuthPage>
  );
}

export function OperationsInvitationPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { establishSession } = useAuth();
  const uid = searchParams.get("uid");
  const membership = searchParams.get("membership");
  const token = searchParams.get("token");
  const [validating, setValidating] = useState(true);
  const [invitation, setInvitation] = useState(null);
  const [password, setPassword] = useState("");
  const [passwordConfirm, setPasswordConfirm] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function validateInvitation() {
      if (!uid || !membership || !token) {
        setError("This invitation link is incomplete.");
        setValidating(false);
        return;
      }
      try {
        const response = await apiClient.post("/auth/organization-invitation/validate/", {
          uid,
          membership,
          token,
        });
        if (active) setInvitation(response.data);
      } catch (validationError) {
        if (active) setError(errorMessage(validationError, "This invitation is invalid or has expired."));
      } finally {
        if (active) setValidating(false);
      }
    }
    validateInvitation();
    return () => { active = false; };
  }, [uid, membership, token]);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (invitation?.requires_password && password !== passwordConfirm) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      const response = await apiClient.post("/auth/organization-invitation/accept/", {
        uid,
        membership,
        token,
        ...(invitation?.requires_password
          ? { password, password_confirm: passwordConfirm }
          : {}),
      });
      if (!response.data?.token || !response.data?.user) {
        throw new Error("The invitation response did not include a valid Operations session.");
      }
      establishSession(response.data.token, response.data.user);
      navigate("/dashboard", { replace: true });
    } catch (acceptError) {
      setError(errorMessage(acceptError, "Unable to accept this invitation."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthPage
      title="Join your Operations team"
      description={
        invitation
          ? `${invitation.organization_name} invited you as ${invitation.role_display}.`
          : "Use your organization invitation to set up Operations Portal access."
      }
    >
      {validating ? (
        <p className="mt-6 text-sm text-surface-500">Checking your invitation...</p>
      ) : invitation ? (
        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <ErrorMessage>{error}</ErrorMessage>
          <p className="rounded-lg bg-surface-50 px-3 py-2 text-sm text-surface-700">{invitation.email}</p>
          {invitation.requires_password ? (
            <>
              <p className="text-sm text-surface-600">Create a password to activate your new account.</p>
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
          <button type="submit" disabled={submitting} className="min-h-11 w-full rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white disabled:opacity-60">
            {submitting ? "Accepting invitation..." : "Accept invitation & continue"}
          </button>
        </form>
      ) : (
        <div className="mt-6 space-y-4">
          <ErrorMessage>{error || "This invitation is invalid or has expired."}</ErrorMessage>
          <Link to="/login" className="text-sm font-semibold text-primary-800 hover:underline">Go to sign in</Link>
        </div>
      )}
    </AuthPage>
  );
}
