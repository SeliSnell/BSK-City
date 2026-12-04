import React, { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { AlertCircle, Building2, Lock, Mail } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { ThemeToggle } from "../components/ThemeToggle";

export function LoginPage() {
  const { isAuthenticated, isOperationsUser, loading, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (loading) return null;
  if (isAuthenticated && isOperationsUser) {
    return <Navigate to="/dashboard" replace />;
  }
  if (isAuthenticated) {
    return <Navigate to="/access-denied" replace />;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(email, password);
      navigate(location.state?.from?.pathname || "/dashboard", { replace: true });
    } catch (loginError) {
      setError(
        loginError?.errors?.non_field_errors?.[0] ||
          loginError?.message ||
          "Invalid email or password.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="relative flex min-h-screen items-center justify-center bg-surface-50 p-4">
      <ThemeToggle className="absolute right-4 top-4 border border-surface-200 bg-white shadow-sm" />
      <section className="w-full max-w-md rounded-2xl border border-surface-200 bg-white p-8 shadow-soft">
        <div className="mb-8 text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-primary-950 text-accent-400">
            <Building2 className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-bold text-surface-950">BSK City Operations</h1>
          <p className="mt-1 text-xs text-surface-500">Estate maintenance & field operations</p>
        </div>
        {error && (
          <div role="alert" className="mb-5 flex gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
        <form onSubmit={handleSubmit} className="space-y-4">
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium text-surface-700">Email address</span>
            <span className="relative block">
              <Mail className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" />
              <input
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                className="min-h-11 w-full rounded-lg border border-surface-300 pl-10 pr-3 text-sm outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
                placeholder="name@bskcity.com"
              />
            </span>
          </label>
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium text-surface-700">Password</span>
            <span className="relative block">
              <Lock className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" />
              <input
                type="password"
                required
                autoComplete="current-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className="min-h-11 w-full rounded-lg border border-surface-300 pl-10 pr-3 text-sm outline-none focus:border-primary-600 focus:ring-2 focus:ring-primary-100"
                placeholder="••••••••"
              />
            </span>
          </label>
          <button
            type="submit"
            disabled={submitting}
            className="min-h-11 w-full rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white hover:bg-primary-900 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? "Signing in..." : "Sign in"}
          </button>
        </form>
        <div className="mt-5 flex items-center justify-between border-t border-surface-100 pt-4 text-sm">
          <Link to="/forgot-password" className="font-medium text-primary-800 hover:underline">
            Forgot password?
          </Link>
          <span className="text-right text-xs text-surface-500">
            Staff access is by invitation
          </span>
        </div>
      </section>
    </main>
  );
}
