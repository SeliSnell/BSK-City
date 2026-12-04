import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../contexts/AuthContext";
import { Button } from "../../components/common/Button";
import { Input } from "../../components/common/Input";
import { Building2, Lock, Mail, User, Phone, AlertCircle } from "lucide-react";
import apiClient from "../../api/client";

export function RegisterPage() {
  const [formData, setFormData] = useState({
    firstName: "",
    lastName: "",
    organizationName: "",
    email: "",
    phone: "",
    password: "",
    passwordConfirm: "",
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const { login } = useAuth();
  const navigate = useNavigate();

  const handleChange = (field, value) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);

    if (formData.password !== formData.passwordConfirm) {
      setError("Passwords do not match.");
      return;
    }

    if (formData.password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }

    setLoading(true);

    try {
      const response = await apiClient.post("/auth/register/", {
        email: formData.email,
        password: formData.password,
        password_confirm: formData.passwordConfirm,
        first_name: formData.firstName,
        last_name: formData.lastName,
        phone_number: formData.phone,
        organization_name: formData.organizationName,
        portal: "management",
      });

      const { token, user } = response.data;
      login(token, user);
      navigate("/portal");
    } catch (err) {
      console.error("Registration failed:", err);
      let errorMsg = err.message || "Registration failed. Please check your information.";
      if (err.errors) {
        if (err.errors.email) {
          errorMsg = Array.isArray(err.errors.email) ? err.errors.email[0] : err.errors.email;
        } else if (err.errors.organization_name) {
          errorMsg = Array.isArray(err.errors.organization_name)
            ? err.errors.organization_name[0]
            : err.errors.organization_name;
        } else if (err.errors.password) {
          errorMsg = Array.isArray(err.errors.password) ? err.errors.password[0] : err.errors.password;
        }
      }
      setError(errorMsg);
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
            Create Your Organization
          </h1>
          <p className="text-xs text-surface-500 mt-1">
            Set up your workspace and become its organization administrator
          </p>
        </div>

        {error && (
          <div className="mb-5 p-3.5 rounded-lg bg-rose-50 border border-rose-200 flex items-start gap-2.5 text-xs text-rose-700">
            <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0 mt-0.5" />
            <div>{error}</div>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3.5">
          <div className="grid grid-cols-2 gap-3">
            <Input
              label="First Name"
              required
              icon={User}
              value={formData.firstName}
              onChange={(e) => handleChange("firstName", e.target.value)}
              placeholder="Kwame"
            />
            <Input
              label="Last Name"
              required
              value={formData.lastName}
              onChange={(e) => handleChange("lastName", e.target.value)}
              placeholder="Mensah"
            />
          </div>

          <Input
            label="Organization Name"
            required
            icon={Building2}
            value={formData.organizationName}
            onChange={(e) => handleChange("organizationName", e.target.value)}
            placeholder="Kwame Mensah Properties"
          />

          <Input
            label="Work Email Address"
            type="email"
            required
            icon={Mail}
            value={formData.email}
            onChange={(e) => handleChange("email", e.target.value)}
            placeholder="kwame.mensah@bskcity.com"
          />

          <Input
            label="Phone Number"
            type="tel"
            icon={Phone}
            value={formData.phone}
            onChange={(e) => handleChange("phone", e.target.value)}
            placeholder="+233 24 123 4567"
            helperText="Ghana mobile number for estate notifications"
          />

          <Input
            label="Password"
            type="password"
            required
            icon={Lock}
            value={formData.password}
            onChange={(e) => handleChange("password", e.target.value)}
            placeholder="••••••••"
            helperText="Must be at least 8 characters"
          />

          <Input
            label="Confirm Password"
            type="password"
            required
            icon={Lock}
            value={formData.passwordConfirm}
            onChange={(e) => handleChange("passwordConfirm", e.target.value)}
            placeholder="••••••••"
          />

          <Button
            type="submit"
            loading={loading}
            className="w-full mt-3"
          >
            Create Account &amp; Continue
          </Button>
        </form>

        <div className="mt-6 pt-5 border-t border-surface-100 text-center text-xs text-surface-500">
          <span>Already have an account? </span>
          <Link
            to="/login"
            className="text-primary-800 hover:text-primary-950 font-semibold hover:underline"
          >
            Sign in
          </Link>
        </div>
      </div>
    </div>
  );
}
