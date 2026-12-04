import React from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import {
  LayoutDashboard,
  Wrench,
  ClipboardCheck,
  Key,
  Users2,
  Megaphone,
  LogOut,
  ArrowLeft,
} from "lucide-react";
import { useAuth } from "../../contexts/AuthContext";
import { OrganizationSwitcher } from "../common/OrganizationSwitcher";

export function OperationsLayout() {
  const { user, logout } = useAuth();

  const navItems = [
    { label: "Operations Dashboard", to: "/operations/dashboard", icon: LayoutDashboard },
    { label: "Maintenance Tickets", to: "/operations/maintenance", icon: Wrench },
    { label: "Property Inspections", to: "/operations/inspections", icon: ClipboardCheck },
    { label: "Move-In & Handover", to: "/operations/handover", icon: Key },
    { label: "Contractors", to: "/operations/contractors", icon: Users2 },
    { label: "Announcements", to: "/operations/announcements", icon: Megaphone },
  ];

  return (
    <div className="min-h-screen flex bg-surface-50">
      <aside className="w-64 bg-surface-900 text-white flex flex-col flex-shrink-0">
        <div className="h-16 px-6 flex items-center justify-between border-b border-surface-800">
          <div>
            <span className="font-semibold text-sm tracking-wide">BSK City</span>
            <span className="block text-[10px] text-surface-400 uppercase tracking-wider">
              Estate Operations
            </span>
          </div>
        </div>

        <div className="p-3">
          <Link
            to="/management/dashboard"
            className="flex items-center gap-2 px-3 py-2 text-xs text-surface-300 hover:text-white bg-surface-800/60 rounded-md transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Back to Management</span>
          </Link>
        </div>

        <OrganizationSwitcher className="px-4 pb-4 border-b border-surface-800" />

        <nav className="flex-1 px-3 py-2 space-y-1 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
                    isActive
                      ? "bg-accent-600/25 text-accent-300 font-semibold"
                      : "text-surface-300 hover:text-white hover:bg-surface-800"
                  }`
                }
              >
                <Icon className="w-4 h-4" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-surface-800 flex items-center justify-between">
          <div className="truncate text-xs">
            <p className="font-medium text-white truncate">
              {user?.first_name || "Operations Staff"}
            </p>
            <p className="text-[10px] text-surface-400">Estate Operations</p>
          </div>
          <button
            onClick={logout}
            title="Logout"
            className="text-surface-400 hover:text-rose-400 p-1"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white border-b border-surface-200 px-6 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-surface-800">Estate Operations & Facilities</h2>
        </header>

        <main className="flex-1 p-6 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
