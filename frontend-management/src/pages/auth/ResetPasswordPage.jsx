import React, { useState, useEffect } from "react";
import { Link, useSearchParams, useNavigate } from "react-router-dom";
import { Button } from "../../components/common/Button";
import { Input } from "../../components/common/Input";
import { Building2, Lock, CheckCircle2, AlertCircle, ArrowLeft } from "lucide-react";
import apiClient from "../../api/client";

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const uid = searchParams.get("uid");
  const token = searchParams.get("token");
  const navigate = useNavigate();

  const [validating, setValidating] = useState(true);
  const [tokenValid, setTokenValid] = useState(false);
  const [userEmail, setUserEmail] = useState("");

  const [password, setPassword] = useState("");
  const [passwordConfirm, setPasswordConfirm] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    async function validateToken() {
      if (!uid || !token) {
        setValidating(false);
        setTokenValid(false);
        setError("Invalid or missing password reset link.");
        return;
      }

      try {
        const response = await apiClient.post("/auth/password-reset/validate-token/", {
          uid,
          token,
        });
        setTokenValid(true);
        setUserEmail(response.data?.email || "");
      } catch (err) {
        console.error("Token validation failed:", err);
        setTokenValid(false);
        setError(err.message || "This password reset link has expired or is invalid.");
      } finally {
        setValidating(false);
      }
    }

    validateToken();
  }, [uid, token]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);

    if (password !== passwordConfirm) {
      setError("Passwords do not match.");
      return;
    }

    if (password.length < 8) {
      setError("Password must be at least 8 characters long.");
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
      setSuccess(true);
    } catch (err) {
      console.error("Password reset confirmation failed:", err);
      let errorMsg = err.message || "Failed to reset password. Please try again.";
      if (err.errors?.new_password) {
        errorMsg = Array.isArray(err.errors.new_password)
          ? err.errors.new_password[0]
          : err.errors.new_password;
      }
      setError(errorMsg);
    } finally {
      setSubmitting(false);
    }
  };

  if (validating) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-surface-50 p-4">
        <div className="w-full max-w-md bg-white rounded-2xl shadow-sm border border-surface-200 p-8 text-center space-y-3">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-950 mx-auto"></div>
          <p className="text-xs text-surface-500">Validating password reset security token...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-surface-50 p-4">
      <div className="w-full max-w-md bg-white rounded-2xl shadow-sm border border-surface-200 p-8">
        <div className="text-center mb-6">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-xl bg-primary-950 text-accent-400 mb-3 shadow-inner">
            <Building2 className="w-6 h-6" />
          </div>
          <h1 className="text-xl font-bold text-surface-900 tracking-tight">
            Create New Password
          </h1>
          <p className="text-xs text-surface-500 mt-1">
            {userEmail ? `Resetting credentials for ${userEmail}` : "Choose a new secure password"}
          </p>
        </div>

        {success ? (
          <div className="text-center space-y-4 py-2">
            <div className="inline-flex items-center justify-center w-12 h-12 rounded-full bg-emerald-50 text-emerald-600 mb-1">
              <CheckCircle2 className="w-6 h-6" />
            </div>
            <h2 className="text-base font-semibold text-surface-900">Password Changed</h2>
            <p className="text-xs text-surface-600 leading-relaxed">
              Your password has been reset successfully. All active sessions have been securely updated.
            </p>
            <div className="pt-4">
              <Button
                onClick={() => navigate("/login")}
                className="w-full"
              >
                Proceed to Sign In
              </Button>
            </div>
          </div>
        ) : !tokenValid ? (
          <div className="text-center space-y-4 py-2">
            <div className="inline-flex items-center justify-center w-12 h-12 rounded-full bg-rose-50 text-rose-600 mb-1">
              <AlertCircle className="w-6 h-6" />
            </div>
            <h2 className="text-base font-semibold text-surface-900">Link Expired or Invalid</h2>
            <p className="text-xs text-surface-600 leading-relaxed">
              {error || "This password reset link is invalid or has already been used."}
            </p>
            <div className="pt-4 space-y-2">
              <Link to="/forgot-password">
                <Button className="w-full">
                  Request New Reset Link
                </Button>
              </Link>
              <Link to="/login">
                <Button variant="ghost" className="w-full text-xs">
                  Back to Sign In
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
                label="New Password"
                type="password"
                required
                icon={Lock}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                helperText="Must be at least 8 characters long"
              />

              <Input
                label="Confirm New Password"
                type="password"
                required
                icon={Lock}
                value={passwordConfirm}
                onChange={(e) => setPasswordConfirm(e.target.value)}
                placeholder="••••••••"
              />

              <Button
                type="submit"
                loading={submitting}
                className="w-full mt-2"
              >
                Save New Password
              </Button>
            </form>

            <div className="mt-6 pt-5 border-t border-surface-100 text-center">
              <Link
                to="/login"
                className="inline-flex items-center gap-1.5 text-xs font-medium text-surface-600 hover:text-surface-900"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                <span>Cancel and return to sign in</span>
              </Link>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

