import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowLeft, Building2, CheckCircle2, LockKeyhole, Mail } from "lucide-react";
import apiClient from "../../api/client";

function AuthCard({ title, description, children }) {
  return (
    <main className="flex min-h-screen items-center justify-center bg-surface-50 px-4 py-10">
      <div className="w-full max-w-md rounded-3xl border border-surface-200 bg-white p-6 shadow-soft sm:p-8">
        <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary-950 text-accent-300">
          <Building2 aria-hidden="true" className="h-6 w-6" />
        </div>
        <h1 className="mt-6 text-2xl font-bold tracking-tight text-surface-950">{title}</h1>
        <p className="mt-2 text-sm leading-6 text-surface-600">{description}</p>
        {children}
      </div>
    </main>
  );
}

function ErrorMessage({ children }) {
  if (!children) return null;
  return (
    <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
      {children}
    </p>
  );
}

export function ResidentForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await apiClient.post("/auth/password-reset/", { email, portal: "resident" });
      setSubmitted(true);
    } catch (requestError) {
      setError(requestError.message || "Unable to request a password reset.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthCard
      title="Reset your password"
      description="We’ll send a secure password reset link if an account exists for that email."
    >
      {submitted ? (
        <div className="mt-6 space-y-4">
          <div className="flex items-start gap-3 rounded-xl border border-accent-200 bg-accent-50 p-4 text-sm text-accent-950">
            <CheckCircle2 aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0" />
            <p>If an account is associated with {email}, a reset link has been sent.</p>
          </div>
          <Link to="/login" className="inline-flex items-center gap-2 text-sm font-semibold text-primary-800 hover:underline">
            <ArrowLeft aria-hidden="true" className="h-4 w-4" /> Back to sign in
          </Link>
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
                className="min-h-12 w-full rounded-xl border border-surface-300 pl-10 pr-3 text-sm outline-none focus:border-primary-600 focus:ring-4 focus:ring-primary-100"
                placeholder="name@example.com"
              />
            </span>
          </label>
          <button type="submit" disabled={submitting} className="min-h-12 w-full rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900 disabled:opacity-60">
            {submitting ? "Sending..." : "Send reset link"}
          </button>
          <Link to="/login" className="inline-flex items-center gap-2 text-sm font-medium text-surface-600 hover:text-primary-800">
            <ArrowLeft aria-hidden="true" className="h-4 w-4" /> Back to sign in
          </Link>
        </form>
      )}
    </AuthCard>
  );
}

export function ResidentResetPasswordPage() {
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
        if (active) setError(validationError.message || "This password reset link is invalid or expired.");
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
      setError(resetError.message || "Unable to reset your password.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthCard
      title="Choose a new password"
      description={email ? `Resetting password for ${email}` : "Set a new password for your resident account."}
    >
      {validating ? (
        <p className="mt-6 text-sm text-surface-500">Checking reset link...</p>
      ) : reset ? (
        <div className="mt-6 space-y-4">
          <p role="status" className="rounded-xl border border-accent-200 bg-accent-50 p-4 text-sm text-accent-950">
            Your password was changed. You can now sign in with your new password.
          </p>
          <Link to="/login" className="flex min-h-12 items-center justify-center rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900">
            Go to sign in
          </Link>
        </div>
      ) : !valid ? (
        <div className="mt-6 space-y-4">
          <ErrorMessage>{error || "This reset link is invalid or expired."}</ErrorMessage>
          <Link to="/forgot-password" className="text-sm font-semibold text-primary-800 hover:underline">
            Request another link
          </Link>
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
                className="min-h-12 w-full rounded-xl border border-surface-300 pl-10 pr-3 text-sm outline-none focus:border-primary-600 focus:ring-4 focus:ring-primary-100"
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
              className="min-h-12 w-full rounded-xl border border-surface-300 px-3 text-sm outline-none focus:border-primary-600 focus:ring-4 focus:ring-primary-100"
            />
          </label>
          <button type="submit" disabled={submitting} className="min-h-12 w-full rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900 disabled:opacity-60">
            {submitting ? "Saving..." : "Save new password"}
          </button>
        </form>
      )}
    </AuthCard>
  );
}
