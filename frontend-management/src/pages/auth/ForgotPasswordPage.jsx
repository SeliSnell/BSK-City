import React, { useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "../../components/common/Button";
import { Input } from "../../components/common/Input";
import { Building2, Mail, ArrowLeft, CheckCircle2, AlertCircle } from "lucide-react";
import apiClient from "../../api/client";

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      await apiClient.post("/auth/password-reset/", { email, portal: "management" });
      setSubmitted(true);
    } catch (err) {
      console.error("Password reset request failed:", err);
      setError(err.message || "Failed to process request. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-surface-50 p-4">
      <div className="w-full max-w-md bg-white rounded-2xl shadow-sm border border-surface-200 p-8">
        <div className="text-center mb-6">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-xl bg-primary-950 text-accent-400 mb-3 shadow-inner">
            <Building2 className="w-6 h-6" />
          </div>
          <h1 className="text-xl font-bold text-surface-900 tracking-tight">
            Reset Password
          </h1>
          <p className="text-xs text-surface-500 mt-1">
            We will send a secure link to your email to reset your credentials
          </p>
        </div>

        {submitted ? (
          <div className="text-center space-y-4 py-2">
            <div className="inline-flex items-center justify-center w-12 h-12 rounded-full bg-emerald-50 text-emerald-600 mb-1">
              <CheckCircle2 className="w-6 h-6" />
            </div>
            <h2 className="text-base font-semibold text-surface-900">Check your inbox</h2>
            <p className="text-xs text-surface-600 leading-relaxed">
              If an account is associated with <strong>{email}</strong>, we have sent a secure password reset link. The link is valid for 24 hours.
            </p>
            <div className="pt-4">
              <Link to="/login">
                <Button variant="outline" className="w-full">
                  Return to Sign In
                </Button>
              </Link>
            </div>
          </div>
        ) : (
          <>
            {error && (
              <div className="mb-5 p-3.5 rounded-lg bg-rose-50 border border-rose-200 flex items-start gap-2.5 text-xs text-rose-700">
                <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0 mt-0.5" />
                <div>{error}</div>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <Input
                label="Registered Email Address"
                type="email"
                required
                icon={Mail}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="name@bskcity.com"
                autoComplete="email"
              />

              <Button
                type="submit"
                loading={loading}
                className="w-full mt-2"
              >
                Send Reset Link
              </Button>
            </form>

            <div className="mt-6 pt-5 border-t border-surface-100 text-center">
              <Link
                to="/login"
                className="inline-flex items-center gap-1.5 text-xs font-medium text-surface-600 hover:text-surface-900"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                <span>Back to sign in</span>
              </Link>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

