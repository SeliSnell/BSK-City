import React, { useEffect, useState } from "react";
import {
  ClipboardCheck,
  Hammer,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Megaphone,
  Menu,
  UsersRound,
  Wrench,
  X,
} from "lucide-react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { useOrganization } from "../contexts/OrganizationContext";
import { ThemeToggle } from "./ThemeToggle";

const navigation = [
  { label: "Dashboard", to: "/dashboard", icon: LayoutDashboard },
  { label: "Maintenance", to: "/maintenance", icon: Wrench },
  { label: "Work orders", to: "/work-orders", icon: Hammer },
  { label: "Contractors", to: "/contractors", icon: UsersRound },
  { label: "Inspections", to: "/inspections", icon: ClipboardCheck },
  { label: "Handovers", to: "/handovers", icon: KeyRound },
  { label: "Announcements", to: "/announcements", icon: Megaphone },
];

const contractorNavigation = [
  { label: "My assigned jobs", to: "/work-orders", icon: Hammer },
];

function NavigationLinks({ items, onNavigate }) {
  return items.map(({ label, to, icon: Icon }) => (
    <NavLink
      key={to}
      to={to}
      end={to === "/dashboard"}
      onClick={onNavigate}
      className={({ isActive }) =>
        `flex min-h-11 items-center gap-3 rounded-xl px-3 text-sm font-medium transition-colors ${
          isActive
            ? "bg-primary-600 text-white shadow-sm"
            : "text-primary-100 hover:bg-white/10 hover:text-white"
        }`
      }
    >
      <Icon className="h-5 w-5 shrink-0" />
      <span>{label}</span>
    </NavLink>
  ));
}

export function OperationsLayout() {
  const { user, logout } = useAuth();
  const {
    activeOrg,
    organizations,
    activeMembership,
    error: organizationError,
    switchOrganization,
  } = useOrganization();
  const location = useLocation();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const visibleNavigation =
    activeMembership?.role === "CONTRACTOR" ? contractorNavigation : navigation;

  useEffect(() => setDrawerOpen(false), [location.pathname]);

  return (
    <div className="min-h-screen bg-surface-50 lg:pl-64">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col bg-primary-950 px-4 py-6 lg:flex">
        <Link to="/dashboard" className="flex items-center gap-3 px-2">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-accent-400 text-lg font-black text-primary-950">B</span>
          <span>
            <span className="block text-sm font-bold text-white">BSK City</span>
            <span className="block text-xs text-primary-200">Operations portal</span>
          </span>
        </Link>
        <p className="mb-3 mt-10 px-3 text-[11px] font-semibold uppercase tracking-[0.16em] text-primary-300">Estate operations</p>
        <nav className="space-y-1" aria-label="Operations navigation">
          <NavigationLinks items={visibleNavigation} />
        </nav>
        <div className="mt-auto border-t border-white/10 pt-4">
          {organizations.length > 1 && (
            <select
              value={activeOrg?.id || ""}
              onChange={(event) => {
                const organization = organizations.find((item) => item.id === event.target.value);
                if (organization) switchOrganization(organization).catch(() => {});
              }}
              className="mb-3 min-h-10 w-full rounded-lg border border-white/15 bg-white/10 px-3 text-xs text-white outline-none"
              aria-label="Active organization"
            >
              {organizations.map((organization) => (
                <option key={organization.id} value={organization.id} className="text-surface-900">
                  {organization.name}
                </option>
              ))}
            </select>
          )}
          <div className="flex items-center justify-between">
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-white">{user?.first_name || "Operations user"}</p>
              <p className="truncate text-xs text-primary-200">{activeMembership?.role || "Operations"}</p>
            </div>
            <button type="button" onClick={logout} title="Sign out" className="flex h-10 w-10 items-center justify-center rounded-lg text-primary-100 hover:bg-white/10">
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>

      {drawerOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button type="button" aria-label="Close navigation" className="absolute inset-0 bg-surface-950/50" onClick={() => setDrawerOpen(false)} />
          <aside className="relative flex h-full w-[min(84vw,20rem)] flex-col bg-primary-950 px-4 py-5">
            <div className="flex items-center justify-between px-2">
              <Link to="/dashboard" className="flex items-center gap-3">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-accent-400 text-lg font-black text-primary-950">B</span>
                <span className="text-sm font-bold text-white">BSK City Operations</span>
              </Link>
              <button type="button" aria-label="Close navigation" onClick={() => setDrawerOpen(false)} className="flex h-10 w-10 items-center justify-center rounded-lg text-primary-100">
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="mt-8 space-y-1" aria-label="Mobile operations navigation">
              <NavigationLinks
                items={visibleNavigation}
                onNavigate={() => setDrawerOpen(false)}
              />
            </nav>
          </aside>
        </div>
      )}

      <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-surface-200 bg-white px-4 sm:px-6">
        <div className="flex items-center gap-3">
          <ThemeToggle className="text-surface-600 hover:bg-surface-100 lg:text-surface-600" />
          <button type="button" aria-label="Open navigation" onClick={() => setDrawerOpen(true)} className="flex h-10 w-10 items-center justify-center rounded-lg text-surface-700 lg:hidden">
            <Menu className="h-5 w-5" />
          </button>
          <div>
            <p className="text-sm font-semibold text-surface-900">
              {visibleNavigation.find((item) => location.pathname.startsWith(item.to) && item.to !== "/")?.label || "Operations"}
            </p>
            {activeOrg && <p className="text-xs text-surface-500">{activeOrg.name}</p>}
          </div>
        </div>
        <button type="button" onClick={logout} className="hidden min-h-10 items-center gap-2 rounded-lg px-3 text-xs font-semibold text-surface-600 hover:bg-surface-100 lg:flex">
          <LogOut className="h-4 w-4" />
          Sign out
        </button>
      </header>
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
        {organizationError && (
          <p role="alert" className="mb-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
            {organizationError}
          </p>
        )}
        <Outlet />
      </main>
    </div>
  );
}
