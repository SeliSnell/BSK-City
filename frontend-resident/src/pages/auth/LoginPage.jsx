import React, { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Building2, LockKeyhole, Mail } from "lucide-react";
import { useAuth } from "../../contexts/AuthContext";
import { ThemeToggle } from "../../components/ThemeToggle";

export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(email, password);
      navigate(location.state?.from?.pathname || "/dashboard", { replace: true });
    } catch (loginError) {
      setError(loginError.message || "Unable to sign in with those details.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="relative flex min-h-screen items-center justify-center bg-surface-50 px-4 py-10">
      <ThemeToggle className="absolute right-4 top-4 border border-surface-200 bg-white shadow-sm" />
      <div className="w-full max-w-md rounded-3xl border border-surface-200 bg-white p-6 shadow-soft sm:p-8">
        <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary-950 text-accent-300">
          <Building2 aria-hidden="true" className="h-6 w-6" />
        </div>
        <p className="mt-6 text-xs font-semibold uppercase tracking-[0.16em] text-primary-700">BSK City</p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight text-surface-950">Resident sign in</h1>
        <p className="mt-2 text-sm leading-6 text-surface-600">
          Access your home and estate information using the email linked to your resident account.
        </p>

        {error && (
          <p role="alert" className="mt-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
            {error}
          </p>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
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
                className="min-h-12 w-full rounded-xl border border-surface-300 bg-white pl-10 pr-3 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-4 focus:ring-primary-100"
                placeholder="name@example.com"
              />
            </span>
          </label>
          <label className="block space-y-1.5">
            <span className="text-sm font-medium text-surface-700">Password</span>
            <span className="relative block">
              <LockKeyhole aria-hidden="true" className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" />
              <input
                autoComplete="current-password"
                type="password"
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className="min-h-12 w-full rounded-xl border border-surface-300 bg-white pl-10 pr-3 text-sm text-surface-900 outline-none focus:border-primary-600 focus:ring-4 focus:ring-primary-100"
                placeholder="Your password"
              />
            </span>
          </label>
          <button
            type="submit"
            disabled={submitting}
            className="flex min-h-12 w-full items-center justify-center rounded-xl bg-primary-950 px-4 text-sm font-semibold text-white transition-colors hover:bg-primary-900 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? "Signing in..." : "Sign in"}
          </button>
        </form>

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-surface-100 pt-4 text-sm">
          <Link to="/forgot-password" className="font-medium text-primary-800 hover:underline">
            Forgot password?
          </Link>
          <Link to="/dashboard" className="text-surface-500 hover:text-surface-800">
            Back to portal
          </Link>
        </div>
        <p className="mt-4 text-center text-xs text-surface-500">
          Resident access is created by your property manager. Ask them to send an account invitation if you do not have one.
        </p>
      </div>
    </main>
  );
}
