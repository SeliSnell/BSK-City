import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../contexts/AuthContext";
import { Button } from "../../components/common/Button";
import { Input } from "../../components/common/Input";
import { ThemeToggle } from "../../components/common/ThemeToggle";
import { Building2, Lock, Mail, AlertCircle } from "lucide-react";
import apiClient from "../../api/client";

export function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const { login } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const response = await apiClient.post("/auth/login/", {
        email,
        password,
        portal: "management",
      });
      const { token, user } = response.data;
      login(token, user);
      navigate("/portal", { replace: true });
    } catch (err) {
      console.error("Login failed:", err);
      const errorMsg =
        err.message ||
        (err.errors && (err.errors.non_field_errors?.[0] || err.errors.detail)) ||
        "Invalid email or password. Please try again.";
      setError(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative min-h-screen flex items-center justify-center bg-surface-50 p-4">
      <ThemeToggle className="absolute right-4 top-4 border border-surface-200 bg-white shadow-sm" />
      <div className="w-full max-w-md bg-white rounded-2xl shadow-sm border border-surface-200 p-8">
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-xl bg-primary-950 text-accent-400 mb-3 shadow-inner">
            <Building2 className="w-6 h-6" />
          </div>
          <h1 className="text-xl font-bold text-surface-900 tracking-tight">
            BSK City Platform
          </h1>
          <p className="text-xs text-surface-500 mt-1">
            Management &amp; Property Operations Portal
          </p>
        </div>

        {error && (
          <div className="mb-5 p-3.5 rounded-lg bg-rose-50 border border-rose-200 flex items-start gap-2.5 text-xs text-rose-700">
            <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0 mt-0.5" />
            <div>{error}</div>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <Input
            label="Email Address"
            type="email"
            required
            icon={Mail}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="name@bskcity.com"
            autoComplete="email"
          />

          <Input
            label="Password"
            type="password"
            required
            icon={Lock}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="••••••••"
            autoComplete="current-password"
          />

          <div className="flex items-center justify-between text-xs pt-1">
            <label className="flex items-center gap-2 cursor-pointer select-none text-surface-600">
              <input
                type="checkbox"
                className="w-3.5 h-3.5 rounded border-surface-300 text-primary-950 focus:ring-primary-500"
              />
              <span>Remember me</span>
            </label>
            <Link
              to="/forgot-password"
              className="text-primary-800 hover:text-primary-950 font-medium hover:underline"
            >
              Forgot password?
            </Link>
          </div>

          <Button
            type="submit"
            loading={loading}
            className="w-full mt-2"
          >
            Sign In
          </Button>
        </form>

        <div className="mt-6 pt-6 border-t border-surface-100 text-center text-xs text-surface-500">
          <span>New to BSK City? </span>
          <Link
            to="/register"
            className="text-primary-800 hover:text-primary-950 font-semibold hover:underline"
          >
            Create an organization
          </Link>
        </div>
      </div>
    </div>
  );
}
