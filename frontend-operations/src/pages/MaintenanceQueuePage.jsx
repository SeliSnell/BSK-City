import React, { useEffect, useState } from "react";
import { AlertCircle, Search, Wrench, X } from "lucide-react";
import { Link } from "react-router-dom";
import apiClient from "../api/client";

const statuses = [
  ["", "All statuses"],
  ["SUBMITTED", "Submitted"],
  ["UNDER_REVIEW", "Under review"],
  ["APPROVED", "Approved"],
  ["ASSIGNED", "Assigned"],
  ["IN_PROGRESS", "In progress"],
  ["ON_HOLD", "On hold"],
  ["COMPLETED", "Completed"],
  ["CONFIRMED", "Confirmed"],
  ["REJECTED", "Rejected"],
  ["REOPENED", "Reopened"],
];

const categories = [
  ["", "All categories"],
  ["PLUMBING", "Plumbing"],
  ["ELECTRICAL", "Electrical"],
  ["STRUCTURAL", "Structural"],
  ["AIR_CONDITIONING", "Air conditioning"],
  ["DOORS_WINDOWS", "Doors and windows"],
  ["PAINTING", "Painting"],
  ["SECURITY", "Security"],
  ["LANDSCAPING", "Landscaping"],
  ["GENERAL", "General"],
  ["OTHER", "Other"],
];

const nextStatuses = {
  SUBMITTED: ["UNDER_REVIEW", "REJECTED"],
  UNDER_REVIEW: ["APPROVED", "IN_PROGRESS", "ON_HOLD", "COMPLETED", "REJECTED"],
  APPROVED: ["ASSIGNED", "IN_PROGRESS", "ON_HOLD", "REJECTED"],
  ASSIGNED: ["IN_PROGRESS", "ON_HOLD", "REJECTED"],
  IN_PROGRESS: ["ON_HOLD", "COMPLETED"],
  ON_HOLD: ["UNDER_REVIEW", "APPROVED", "IN_PROGRESS", "COMPLETED", "REJECTED"],
  REOPENED: ["UNDER_REVIEW", "APPROVED", "IN_PROGRESS", "REJECTED"],
};

function statusLabel(status) {
  return statuses.find(([value]) => value === status)?.[1] || status;
}

export function MaintenanceQueuePage() {
  const [items, setItems] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [category, setCategory] = useState("");
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState(null);
  const [targetStatus, setTargetStatus] = useState("");
  const [response, setResponse] = useState("");
  const [updating, setUpdating] = useState(false);
  const [updateError, setUpdateError] = useState("");

  async function loadQueue(requestedPage = page) {
    setLoading(true);
    setError("");
    try {
      const params = {};
      if (status) params.status = status;
      if (category) params.category = category;
      if (search.trim()) params.search = search.trim();
      params.page = requestedPage;
      const result = await apiClient.get("/maintenance/requests/", { params });
      setItems(result.data.results || []);
      setCount(result.data.count || 0);
      setPage(result.data.page || requestedPage);
      setTotalPages(result.data.total_pages || 1);
    } catch (requestError) {
      setError(requestError?.message || "Unable to load maintenance requests.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadQueue();
  }, [status, category, page]);

  function searchQueue() {
    if (page !== 1) {
      setPage(1);
      return;
    }
    loadQueue(1);
  }

  async function openRequest(request) {
    setSelected(request);
    setTargetStatus("");
    setResponse("");
    setUpdateError("");
  }

  async function refreshSelected(requestId) {
    const result = await apiClient.get(`/maintenance/requests/${requestId}/`);
    setSelected(result.data);
  }

  async function submitUpdate(event) {
    event.preventDefault();
    if (!selected || !targetStatus || !response.trim()) return;
    setUpdating(true);
    setUpdateError("");
    try {
      await apiClient.post(`/maintenance/requests/${selected.id}/updates/`, {
        status: targetStatus,
        response: response.trim(),
      });
      await refreshSelected(selected.id);
      await loadQueue();
      setTargetStatus("");
      setResponse("");
    } catch (requestError) {
      setUpdateError(
        requestError?.errors?.status?.[0] ||
          requestError?.errors?.response?.[0] ||
          requestError?.message ||
          "Unable to update the maintenance request.",
      );
    } finally {
      setUpdating(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-surface-950">Maintenance tickets</h1>
        <p className="mt-1 text-sm text-surface-500">
          Review, update, hold, reject, complete, or reopen resident maintenance requests.
        </p>
      </div>

      <section className="rounded-xl border border-surface-200 bg-white p-4">
        <div className="grid gap-3 md:grid-cols-[minmax(0,1fr)_12rem_12rem]">
          <label className="relative">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              onKeyDown={(event) => event.key === "Enter" && searchQueue()}
              placeholder="Search property, unit, tenant, or issue"
              className="min-h-11 w-full rounded-lg border border-surface-300 pl-10 pr-3 text-sm outline-none focus:border-primary-600"
            />
          </label>
          <select
            value={status}
            onChange={(event) => {
              setStatus(event.target.value);
              setPage(1);
            }}
            className="min-h-11 rounded-lg border border-surface-300 px-3 text-sm"
            aria-label="Filter by status"
          >
            {statuses.map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
          <select
            value={category}
            onChange={(event) => {
              setCategory(event.target.value);
              setPage(1);
            }}
            className="min-h-11 rounded-lg border border-surface-300 px-3 text-sm"
            aria-label="Filter by category"
          >
            {categories.map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </div>
        <button
          type="button"
          onClick={searchQueue}
          className="mt-3 min-h-10 rounded-lg bg-primary-950 px-4 text-xs font-semibold text-white hover:bg-primary-900 md:hidden"
        >
          Search
        </button>
      </section>

      {loading ? (
        <div className="rounded-xl border border-surface-200 bg-white p-6 text-sm text-surface-500">
          Loading maintenance tickets...
        </div>
      ) : error ? (
        <div role="alert" className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      ) : (
        <section className="overflow-hidden rounded-xl border border-surface-200 bg-white">
          <div className="border-b border-surface-200 px-5 py-4">
            <h2 className="text-sm font-semibold text-surface-900">{count} maintenance ticket{count === 1 ? "" : "s"}</h2>
          </div>
          {items.length ? (
            <div className="divide-y divide-surface-100">
              {items.map((item) => (
                <button
                  type="button"
                  key={item.id}
                  onClick={() => openRequest(item)}
                  className="w-full px-5 py-4 text-left hover:bg-surface-50"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-surface-900">
                        {item.property_name}
                        {item.property_unit_name ? ` — ${item.property_unit_name}` : ""}
                      </p>
                      <p className="mt-1 text-xs text-surface-500">
                        {item.category_display} · {item.tenant_name}
                      </p>
                    </div>
                    <span className="rounded-full bg-surface-100 px-2.5 py-1 text-[11px] font-semibold text-surface-700">
                      {item.status_display}
                    </span>
                  </div>
                  <p className="mt-3 line-clamp-2 text-xs leading-5 text-surface-600">{item.description}</p>
                </button>
              ))}
            </div>
          ) : (
            <div className="flex flex-col items-center px-5 py-12 text-center">
              <Wrench className="h-8 w-8 text-surface-300" />
              <p className="mt-3 text-sm text-surface-500">No maintenance tickets match these filters.</p>
            </div>
          )}
        </section>
      )}
      {!loading && !error && totalPages > 1 && (
        <div className="flex items-center justify-between rounded-xl border border-surface-200 bg-white px-4 py-3">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => setPage((current) => current - 1)}
            className="min-h-9 rounded-lg border border-surface-300 px-3 text-xs font-semibold text-surface-700 disabled:opacity-50"
          >
            Previous
          </button>
          <p className="text-xs text-surface-500">
            Page {page} of {totalPages} · {count} tickets
          </p>
          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => setPage((current) => current + 1)}
            className="min-h-9 rounded-lg border border-surface-300 px-3 text-xs font-semibold text-surface-700 disabled:opacity-50"
          >
            Next
          </button>
        </div>
      )}

      {selected && (
        <div className="fixed inset-0 z-50">
          <button type="button" aria-label="Close ticket" className="absolute inset-0 bg-surface-950/50" onClick={() => setSelected(null)} />
          <aside className="absolute inset-y-0 right-0 w-full max-w-xl overflow-y-auto bg-white shadow-2xl">
            <div className="sticky top-0 z-10 flex items-start justify-between border-b border-surface-200 bg-white px-5 py-4">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-primary-700">{selected.category_display}</p>
                <h2 className="mt-1 text-lg font-bold text-surface-950">
                  {selected.property_name}
                  {selected.property_unit_name ? ` — ${selected.property_unit_name}` : ""}
                </h2>
              </div>
              <button type="button" aria-label="Close ticket" onClick={() => setSelected(null)} className="flex h-10 w-10 items-center justify-center rounded-lg text-surface-500 hover:bg-surface-100">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="space-y-6 p-5">
              <dl className="grid grid-cols-2 gap-4 rounded-xl border border-surface-200 p-4 text-xs">
                <div><dt className="text-surface-500">Tenant</dt><dd className="mt-1 font-semibold text-surface-900">{selected.tenant_name}</dd></div>
                <div><dt className="text-surface-500">Status</dt><dd className="mt-1 font-semibold text-surface-900">{selected.status_display}</dd></div>
                <div><dt className="text-surface-500">Tenancy</dt><dd className="mt-1 font-semibold text-surface-900">{selected.tenancy_reference}</dd></div>
                <div><dt className="text-surface-500">Access preference</dt><dd className="mt-1 font-semibold text-surface-900">{selected.preferred_access_time || "Not specified"}</dd></div>
              </dl>
              <section>
                <h3 className="text-sm font-semibold text-surface-900">Issue</h3>
                <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-surface-600">{selected.description}</p>
              </section>
              {!["REJECTED", "COMPLETED", "CONFIRMED"].includes(selected.status) && (
                <Link
                  to={`/work-orders?request=${selected.id}`}
                  className="inline-flex min-h-10 items-center rounded-lg bg-primary-950 px-4 text-xs font-semibold text-white hover:bg-primary-900"
                >
                  Create work order
                </Link>
              )}
              <section>
                <h3 className="text-sm font-semibold text-surface-900">Activity timeline</h3>
                <div className="mt-3 space-y-3">
                  {(selected.updates || []).map((update) => (
                    <article key={update.id} className="rounded-lg border border-surface-200 p-3">
                      <div className="flex items-center justify-between gap-3">
                        <span className="text-xs font-semibold text-surface-800">{update.status_display}</span>
                        <span className="text-[11px] text-surface-400">{update.author_label}</span>
                      </div>
                      <p className="mt-2 text-xs leading-5 text-surface-600">{update.response}</p>
                    </article>
                  ))}
                </div>
              </section>
              {(nextStatuses[selected.status] || []).length > 0 ? (
                <form onSubmit={submitUpdate} className="space-y-3 rounded-xl border border-surface-200 p-4">
                  <h3 className="text-sm font-semibold text-surface-900">Update status</h3>
                  {updateError && <p role="alert" className="text-xs text-rose-700">{updateError}</p>}
                  <label className="block">
                    <span className="mb-1.5 block text-xs font-medium text-surface-700">Next status</span>
                    <select
                      required
                      value={targetStatus}
                      onChange={(event) => setTargetStatus(event.target.value)}
                      className="min-h-11 w-full rounded-lg border border-surface-300 px-3 text-sm"
                    >
                      <option value="">Select status</option>
                      {(nextStatuses[selected.status] || []).map((value) => (
                        <option key={value} value={value}>{statusLabel(value)}</option>
                      ))}
                    </select>
                  </label>
                  <label className="block">
                    <span className="mb-1.5 block text-xs font-medium text-surface-700">Resident-visible response</span>
                    <textarea
                      required
                      rows={4}
                      value={response}
                      onChange={(event) => setResponse(event.target.value)}
                      className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm outline-none focus:border-primary-600"
                      placeholder="Explain the next action or resolution..."
                    />
                  </label>
                  <button type="submit" disabled={updating || !targetStatus || !response.trim()} className="min-h-11 w-full rounded-lg bg-primary-950 px-4 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-60">
                    {updating ? "Updating..." : "Send update"}
                  </button>
                </form>
              ) : (
                <p className="rounded-xl border border-surface-200 bg-surface-50 p-4 text-xs text-surface-500">
                  This request is in a terminal or resident-controlled state.
                </p>
              )}
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}
