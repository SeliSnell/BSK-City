import React from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import {
  Home,
  CreditCard,
  Wrench,
  Megaphone,
  FileText,
  User,
  LogOut,
} from "lucide-react";
import { useAuth } from "../../contexts/AuthContext";
import { OrganizationSwitcher } from "../common/OrganizationSwitcher";

export function ResidentLayout() {
  const { user, logout } = useAuth();

  const navItems = [
    { label: "My Residence", to: "/resident/dashboard", icon: Home },
    { label: "Tenancy", to: "/resident/tenancy", icon: FileText },
    { label: "Payments", to: "/resident/payments", icon: CreditCard },
    { label: "Maintenance", to: "/resident/maintenance", icon: Wrench },
    { label: "Announcements", to: "/resident/announcements", icon: Megaphone },
    { label: "Profile", to: "/resident/profile", icon: User },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-surface-50">
      {/* Resident Top Navigation Bar */}
      <header className="h-16 bg-primary-950 text-white px-6 flex items-center justify-between shadow-sm">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-accent-500 flex items-center justify-center font-bold text-primary-950 text-sm">
            B
          </div>
          <div>
            <span className="font-semibold text-sm">BSK City</span>
            <span className="block text-[10px] text-surface-400">Resident Portal</span>
          </div>
        </div>

        <nav className="hidden md:flex items-center gap-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `flex items-center gap-2 px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                    isActive
                      ? "bg-accent-600/20 text-accent-300 font-semibold"
                      : "text-surface-300 hover:text-white hover:bg-primary-900"
                  }`
                }
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <OrganizationSwitcher className="w-32 md:w-48" />

        <div className="flex items-center gap-3">
          <span className="text-xs text-surface-300 hidden sm:inline">
            {user?.first_name || "Resident"}
          </span>
          <button
            onClick={logout}
            className="text-surface-400 hover:text-rose-400 p-1"
            title="Sign out"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-5xl w-full mx-auto p-4 md:p-6">
        <Outlet />
      </main>

      {/* Mobile Bottom Navigation Bar */}
      <div className="md:hidden fixed bottom-0 left-0 right-0 bg-white border-t border-surface-200 px-2 py-1 flex justify-around">
        {navItems.slice(0, 5).map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex flex-col items-center py-1 px-2 text-[10px] ${
                  isActive ? "text-primary-700 font-semibold" : "text-surface-500"
                }`
              }
            >
              <Icon className="w-4 h-4" />
              <span className="mt-0.5">{item.label}</span>
            </NavLink>
          );
        })}
      </div>
    </div>
  );
}
