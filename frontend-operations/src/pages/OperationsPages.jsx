import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  ClipboardCheck,
  Hammer,
  KeyRound,
  Megaphone,
  UsersRound,
  Wrench,
} from "lucide-react";
import { Link } from "react-router-dom";
import apiClient from "../api/client";

const sections = [
  { label: "Maintenance tickets", icon: Wrench, detail: "Maintenance queue and request workflow", to: "/maintenance" },
  { label: "Work orders", icon: Hammer, detail: "Assignments, progress, costs, and completion", to: "/work-orders" },
  { label: "Contractors", icon: UsersRound, detail: "Manage contractor profiles and account links", to: "/contractors" },
  { label: "Inspections", icon: ClipboardCheck, detail: "Schedule inspections, manage checklists, and review history", to: "/inspections" },
  { label: "Handovers", icon: KeyRound, detail: "Keys, meter readings, condition reports, and acknowledgements", to: "/handovers" },
  { label: "Announcements", icon: Megaphone, detail: "Authorized estate communications" },
];

export function OperationsDashboardPage() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function loadStats() {
      setLoading(true);
      setError("");
      try {
        const response = await apiClient.get("/reports/operations-dashboard/");
        if (active) setStats(response.data);
      } catch (requestError) {
        if (active) {
          setError(requestError?.message || "Unable to load operations statistics.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    loadStats();
    return () => {
      active = false;
    };
  }, []);

  const cards = stats
    ? [
        {
          label: "Open maintenance",
          value: stats.open_maintenance_requests,
          icon: Wrench,
          tone: "text-amber-700 bg-amber-50",
        },
        {
          label: "Aged 7+ days",
          value: stats.urgent_maintenance_requests,
          icon: AlertTriangle,
          tone: "text-rose-700 bg-rose-50",
        },
        {
          label: "Inspection workspace",
          value: "Available",
          icon: ClipboardCheck,
          tone: "text-sky-700 bg-sky-50",
          to: "/inspections",
        },
        {
          label: "Overdue work",
          value: stats.overdue_work_orders,
          icon: Hammer,
          tone: "text-violet-700 bg-violet-50",
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-surface-950">Operations workspace</h1>
        <p className="mt-1 text-sm text-surface-500">
          Live estate operations for the active organization.
        </p>
      </div>
      {loading && (
        <div className="rounded-xl border border-surface-200 bg-white p-6 text-sm text-surface-500">
          Loading operations statistics...
        </div>
      )}
      {error && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {error}
        </div>
      )}
      {!loading && stats && (
        <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4" aria-label="Operations summary">
          {cards.map(({ label, value, icon: Icon, tone, to }) => {
            const card = (
              <article className="rounded-xl border border-surface-200 bg-white p-5 shadow-sm">
                <div className="flex items-center justify-between">
                  <p className="text-xs font-medium text-surface-500">{label}</p>
                  <span className={`flex h-9 w-9 items-center justify-center rounded-lg ${tone}`}>
                    <Icon className="h-4 w-4" />
                  </span>
                </div>
                <p className="mt-3 text-2xl font-bold text-surface-950">
                  {value}
                </p>
              </article>
            );
            return to ? (
              <Link key={label} to={to} className="block rounded-xl focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-600">
                {card}
              </Link>
            ) : (
              <div key={label}>{card}</div>
            );
          })}
        </section>
      )}
      {!loading && stats && (
        <div className="grid gap-6 xl:grid-cols-[minmax(0,1.5fr)_minmax(18rem,0.5fr)]">
          <section className="overflow-hidden rounded-xl border border-surface-200 bg-white">
            <div className="border-b border-surface-200 px-5 py-4">
              <h2 className="text-sm font-semibold text-surface-900">Active maintenance queue</h2>
              <p className="mt-1 text-xs text-surface-500">Most recent unresolved resident requests</p>
            </div>
            {stats.recent_maintenance_requests.length ? (
              <div className="divide-y divide-surface-100">
                {stats.recent_maintenance_requests.map((request) => (
                  <article key={request.id} className="px-5 py-4">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-surface-900">
                          {request.property_name}
                          {request.property_unit_name ? ` — ${request.property_unit_name}` : ""}
                        </p>
                        <p className="mt-1 text-xs text-surface-500">
                          {request.category_display} · {request.tenant_name}
                        </p>
                      </div>
                      <span className="rounded-full bg-amber-50 px-2.5 py-1 text-[11px] font-semibold text-amber-700">
                        {request.status_display}
                      </span>
                    </div>
                    <p className="mt-3 line-clamp-2 text-xs leading-5 text-surface-600">
                      {request.description}
                    </p>
                  </article>
                ))}
              </div>
            ) : (
              <p className="px-5 py-8 text-sm text-surface-500">There are no unresolved maintenance requests.</p>
            )}
          </section>
          <aside className="space-y-4">
            <section className="rounded-xl border border-surface-200 bg-white p-5">
              <h2 className="text-sm font-semibold text-surface-900">Maintenance status</h2>
              <dl className="mt-4 space-y-3 text-xs">
                {[
                  ["Submitted", stats.submitted_maintenance_requests],
                  ["Under review", stats.under_review_maintenance_requests],
                  ["In progress", stats.in_progress_maintenance_requests],
                  ["Completed", stats.completed_maintenance_requests],
                  ["Rejected", stats.rejected_maintenance_requests],
                ].map(([label, value]) => (
                  <div key={label} className="flex items-center justify-between">
                    <dt className="text-surface-500">{label}</dt>
                    <dd className="font-semibold text-surface-900">{value}</dd>
                  </div>
                ))}
              </dl>
            </section>
            <section className="rounded-xl border border-surface-200 bg-surface-900 p-5 text-white">
              <h2 className="text-sm font-semibold">Phase 3 availability</h2>
              <p className="mt-2 text-xs leading-5 text-surface-300">
                Maintenance, work orders, inspections, handovers, and contractor management are available. Announcements are coming later.
              </p>
            </section>
          </aside>
        </div>
      )}
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" aria-label="Operations areas">
        {sections.map(({ label, icon: Icon, detail, to }) => {
          const card = (
            <article className="h-full rounded-xl border border-surface-200 bg-white p-5 shadow-sm">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary-50 text-primary-700">
                <Icon className="h-5 w-5" />
              </div>
              <h2 className="mt-4 text-sm font-semibold text-surface-900">{label}</h2>
              <p className="mt-1 text-xs leading-5 text-surface-500">{detail}</p>
              <p className="mt-4 text-[11px] font-semibold uppercase tracking-wider text-accent-700">
                {to ? "Open workspace" : "Available in a later task"}
              </p>
            </article>
          );
          return to ? (
            <Link key={label} to={to} className="block rounded-xl focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-600">
              {card}
            </Link>
          ) : (
            <div key={label}>{card}</div>
          );
        })}
      </section>
    </div>
  );
}

export function ComingSoonPage({ title }) {
  return (
    <section className="rounded-xl border border-surface-200 bg-white p-8">
      <h1 className="text-xl font-bold text-surface-950">{title}</h1>
      <p className="mt-2 text-sm text-surface-500">
        This operations workflow is not enabled yet.
      </p>
    </section>
  );
}
