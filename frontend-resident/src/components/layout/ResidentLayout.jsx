import React, { useEffect, useState } from "react";
import {
  Bell,
  CreditCard,
  FileText,
  Home,
  LogOut,
  Menu,
  Megaphone,
  UserRound,
  Wrench,
  X,
} from "lucide-react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../../contexts/AuthContext";
import { NotificationBell } from "../notifications/NotificationBell";
import { ThemeToggle } from "../ThemeToggle";

const navigation = [
  { label: "Home", to: "/dashboard", icon: Home },
  { label: "My tenancy", to: "/tenancy", icon: FileText },
  { label: "Payments", to: "/payments", icon: CreditCard },
  { label: "Maintenance", to: "/maintenance", icon: Wrench },
  { label: "Notifications", to: "/notifications", icon: Bell },
  { label: "Announcements", to: "/announcements", icon: Megaphone },
  { label: "Documents", to: "/documents", icon: FileText },
  { label: "Profile", to: "/profile", icon: UserRound },
];

function Brand({ compact = false }) {
  return (
    <Link to="/dashboard" className="flex items-center gap-3 rounded-xl outline-none focus-visible:ring-2 focus-visible:ring-accent-400">
      <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-accent-400 text-lg font-black text-primary-950">
        B
      </span>
      <span>
        <span className="block text-sm font-bold tracking-tight text-white">BSK City</span>
        {!compact && <span className="block text-xs text-primary-200">Resident portal</span>}
      </span>
    </Link>
  );
}

function NavigationLinks({ onNavigate, mobile = false }) {
  return navigation.map(({ label, to, icon: Icon }) => (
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
        } ${mobile ? "py-3" : "py-2.5"}`
      }
    >
      <Icon aria-hidden="true" className="h-5 w-5 shrink-0" />
      <span>{label}</span>
    </NavLink>
  ));
}

function AccountControl({ user, logout, onLoggedOut }) {
  const [error, setError] = useState("");

  async function handleLogout() {
    setError("");
    try {
      await logout();
      onLoggedOut?.();
    } catch (logoutError) {
      setError(logoutError.message || "Unable to sign out.");
    }
  }

  if (!user) {
    return (
      <Link
        to="/login"
        className="inline-flex min-h-10 items-center rounded-lg border border-white/20 px-3 text-sm font-semibold text-white hover:bg-white/10"
      >
        Sign in
      </Link>
    );
  }

  return (
    <div className="flex items-center gap-3">
      <span className="hidden text-right sm:block">
        <span className="block text-sm font-semibold text-white">{user.first_name || "Resident"}</span>
        <span className="block text-xs text-primary-200">Resident account</span>
      </span>
      <button
        type="button"
        onClick={handleLogout}
        aria-label="Sign out"
        title={error || "Sign out"}
        className="flex h-10 w-10 items-center justify-center rounded-full bg-white/10 text-white hover:bg-white/20 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent-400"
      >
        <LogOut aria-hidden="true" className="h-4 w-4" />
      </button>
    </div>
  );
}

export function ResidentLayout() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    setDrawerOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!drawerOpen) return undefined;
    function closeOnEscape(event) {
      if (event.key === "Escape") setDrawerOpen(false);
    }
    document.addEventListener("keydown", closeOnEscape);
    return () => document.removeEventListener("keydown", closeOnEscape);
  }, [drawerOpen]);

  return (
    <div className="min-h-screen bg-surface-50 lg:pl-64">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col bg-primary-950 px-4 py-6 lg:flex">
        <div className="px-2"><Brand /></div>
        <p className="mb-3 mt-10 px-3 text-[11px] font-semibold uppercase tracking-[0.16em] text-primary-300">
          Your home
        </p>
        <nav aria-label="Resident navigation" className="space-y-1">
          <NavigationLinks />
        </nav>
        <div className="mt-auto rounded-2xl border border-white/10 bg-white/5 p-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <Bell aria-hidden="true" className="h-4 w-4 text-accent-300" />
            <span>Resident support</span>
          </div>
          <p className="mt-2 text-xs leading-5 text-primary-200">
            Your portal is being connected to your tenancy and estate services.
          </p>
        </div>
      </aside>

      {drawerOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button
            type="button"
            aria-label="Close navigation menu"
            className="absolute inset-0 bg-surface-950/50"
            onClick={() => setDrawerOpen(false)}
          />
          <aside
            aria-label="Resident navigation menu"
            aria-modal="true"
            role="dialog"
            className="relative flex h-full w-[min(84vw,20rem)] flex-col bg-primary-950 px-4 py-5 shadow-soft"
          >
            <div className="flex items-center justify-between px-2">
              <Brand />
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                aria-label="Close navigation menu"
                className="flex h-10 w-10 items-center justify-center rounded-lg text-primary-100 hover:bg-white/10"
              >
                <X aria-hidden="true" className="h-5 w-5" />
              </button>
            </div>
            <p className="mb-3 mt-9 px-3 text-[11px] font-semibold uppercase tracking-[0.16em] text-primary-300">
              Your home
            </p>
            <nav aria-label="Resident navigation" className="space-y-1">
              <NavigationLinks mobile onNavigate={() => setDrawerOpen(false)} />
            </nav>
            <div className="mt-auto border-t border-white/10 pt-4">
              <AccountControl user={user} logout={logout} onLoggedOut={() => setDrawerOpen(false)} />
            </div>
          </aside>
        </div>
      )}

      <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-surface-200 bg-primary-950 px-4 shadow-sm sm:px-6 lg:h-[4.5rem] lg:bg-white">
        <div className="flex items-center gap-3">
          <button
            type="button"
            aria-label="Open navigation menu"
            aria-expanded={drawerOpen}
            onClick={() => setDrawerOpen(true)}
            className="flex h-10 w-10 items-center justify-center rounded-lg text-white hover:bg-white/10 lg:hidden"
          >
            <Menu aria-hidden="true" className="h-5 w-5" />
          </button>
          <div className="lg:hidden"><Brand compact /></div>
          <p className="hidden text-sm font-semibold text-surface-800 lg:block">
            {navigation.find((item) => item.to === location.pathname)?.label || "Resident portal"}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <ThemeToggle className="text-white hover:bg-white/10 hover:text-white lg:text-surface-600 lg:hover:bg-surface-100 lg:hover:text-primary-700" />
          <span className="hidden items-center gap-2 text-xs font-medium text-surface-500 sm:flex lg:hidden">
            <span className="h-2 w-2 rounded-full bg-accent-400" />
            Resident portal
          </span>
          <div className="hidden lg:block">
            <AccountControl user={user} logout={logout} />
          </div>
          {user && <NotificationBell />}
          {!user && (
            <Link to="/login" className="text-sm font-semibold text-white underline-offset-4 hover:underline lg:hidden">
              Sign in
            </Link>
          )}
        </div>
      </header>

      <main className="mx-auto min-h-[calc(100vh-4rem)] max-w-6xl px-4 pb-28 pt-6 sm:px-6 sm:pt-8 lg:min-h-[calc(100vh-4.5rem)] lg:px-8 lg:pb-10">
        <Outlet />
      </main>

      <nav
        aria-label="Quick navigation"
        className="resident-bottom-nav fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-surface-200 bg-white/95 px-1 pt-2 shadow-[0_-8px_24px_rgba(15,23,42,0.06)] backdrop-blur lg:hidden"
      >
        {navigation.slice(0, 4).map(({ label, to, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/dashboard"}
            className={({ isActive }) =>
              `flex min-h-12 flex-col items-center justify-center gap-1 rounded-lg text-[10px] font-medium ${
                isActive ? "text-primary-800" : "text-surface-500"
              }`
            }
          >
            {({ isActive }) => (
              <>
                <Icon aria-hidden="true" className={`h-5 w-5 ${isActive ? "stroke-[2.4]" : ""}`} />
                <span>{label === "Maintenance" ? "Repairs" : label}</span>
              </>
            )}
          </NavLink>
        ))}
        <button
          type="button"
          onClick={() => setDrawerOpen(true)}
          aria-expanded={drawerOpen}
          aria-label="More resident pages"
          className="flex min-h-12 flex-col items-center justify-center gap-1 rounded-lg text-[10px] font-medium text-surface-500"
        >
          <Menu aria-hidden="true" className="h-5 w-5" />
          <span>More</span>
        </button>
      </nav>
    </div>
  );
}
