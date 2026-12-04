import React from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import {
  LayoutDashboard,
  Building2,
  Home,
  Users,
  FileText,
  CreditCard,
  BarChart3,
  LogOut,
  Bell,
  Briefcase,
  ClipboardList,
  Megaphone,
} from "lucide-react";
import { useAuth } from "../../contexts/AuthContext";
import { useOrganization } from "../../contexts/OrganizationContext";
import { OrganizationSwitcher } from "../common/OrganizationSwitcher";
import { ThemeToggle } from "../common/ThemeToggle";

export function ManagementLayout() {
  const { user, logout, isSuperUser } = useAuth();
  const { activeOrg, activeMembership } = useOrganization();

  const navItems = [
    { label: "Dashboard", to: "/dashboard", icon: LayoutDashboard },
    { label: "Estates", to: "/estates", icon: Building2 },
    { label: "Properties", to: "/properties", icon: Home },
    { label: "Property Owners", to: "/owners", icon: Briefcase },
    { label: "Management Assignments", to: "/management-assignments", icon: ClipboardList },
    { label: "Tenants", to: "/tenants", icon: Users },
    { label: "Tenancies", to: "/tenancies", icon: FileText },
    { label: "Payments & Charges", to: "/payments", icon: CreditCard },
    { label: "Announcements", to: "/announcements", icon: Megaphone },
    { label: "Reports", to: "/reports", icon: BarChart3 },
    ...(
      isSuperUser || activeMembership?.role === "ORG_ADMIN"
        ? [{ label: "Team access", to: "/team", icon: Users }]
        : []
    ),
  ];

  return (
    <div className="min-h-screen flex bg-surface-50">
      {/* Sidebar */}
      <aside className="w-64 bg-primary-950 text-white flex flex-col flex-shrink-0">
        <div className="h-16 px-6 flex items-center gap-3 border-b border-primary-900">
          <div className="w-8 h-8 rounded-lg bg-accent-500 flex items-center justify-center font-bold text-primary-950">
            B
          </div>
          <div>
            <span className="font-semibold text-sm tracking-wide">BSK City</span>
            <span className="block text-[10px] text-surface-400 uppercase tracking-wider">
              Management Portal
            </span>
          </div>
        </div>

        {/* Organization Switcher */}
        <OrganizationSwitcher className="p-4 border-b border-primary-900/60" />

        {/* Navigation Links */}
        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
                    isActive
                      ? "bg-primary-600 text-white font-semibold shadow-sm"
                      : "text-surface-300 hover:text-white hover:bg-primary-900/50"
                  }`
                }
              >
                <Icon className="w-4 h-4" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        {/* User Footer */}
        <div className="p-4 border-t border-primary-900 flex items-center justify-between">
          <div className="flex items-center gap-2 overflow-hidden">
            <div className="w-7 h-7 rounded-full bg-primary-800 flex items-center justify-center text-xs font-medium text-surface-200">
              {user?.first_name ? user.first_name[0] : "U"}
            </div>
            <div className="truncate text-xs">
              <p className="font-medium text-white truncate">
                {user?.first_name ? `${user.first_name} ${user.last_name || ""}` : "Staff User"}
              </p>
              <p className="text-[10px] text-surface-400 truncate">{user?.email || "admin@bskcity.com"}</p>
            </div>
          </div>
          <button
            onClick={logout}
            title="Logout"
            className="text-surface-400 hover:text-rose-400 transition-colors p-1"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white border-b border-surface-200 px-6 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="text-xs px-2 py-0.5 rounded bg-surface-100 text-surface-700 font-medium border border-surface-200">
              {activeOrg?.name || "BSK City Estate"}
            </span>
          </div>

          <div className="flex items-center gap-4">
            <ThemeToggle />
            <a
              href={import.meta.env.VITE_OPERATIONS_URL || "http://localhost:5174"}
              target="_blank"
              rel="noreferrer"
              className="text-xs text-surface-600 hover:text-surface-900 underline flex items-center gap-1"
            >
              <span>Operations Portal (:5174)</span>
            </a>
            <button className="relative text-surface-500 hover:text-surface-800 p-1.5 rounded-full hover:bg-surface-100">
              <Bell className="w-4 h-4" />
              <span className="absolute top-1 right-1 w-2 h-2 rounded-full bg-accent-500"></span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-6 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
