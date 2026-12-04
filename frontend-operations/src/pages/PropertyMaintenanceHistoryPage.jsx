import React, { useEffect, useState } from "react";
import { AlertCircle, ArrowLeft, History } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import apiClient from "../api/client";
import { PrivateWorkOrderPhoto } from "../components/PrivateWorkOrderPhoto";

export function PropertyMaintenanceHistoryPage() {
  const { propertyId } = useParams();
  const [history, setHistory] = useState([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function loadHistory() {
      setLoading(true);
      setError("");
      try {
        const response = await apiClient.get(
          `/maintenance/properties/${propertyId}/maintenance-history/`,
          { params: { page, page_size: 20 } },
        );
        if (active) {
          setHistory(response.data.results || []);
          setTotalPages(response.data.total_pages || 1);
        }
      } catch (requestError) {
        if (active) setError(requestError?.message || "Unable to load property history.");
      } finally {
        if (active) setLoading(false);
      }
    }
    loadHistory();
    return () => {
      active = false;
    };
  }, [page, propertyId]);

  return (
    <div className="space-y-6">
      <div>
        <Link to="/work-orders" className="inline-flex items-center gap-2 text-xs font-semibold text-primary-800 hover:underline">
          <ArrowLeft className="h-4 w-4" />
          Work orders
        </Link>
        <h1 className="mt-4 text-xl font-bold text-surface-950">Property maintenance history</h1>
        <p className="mt-1 text-sm text-surface-500">Maintenance requests, work-order progress, costs, and private photo evidence.</p>
      </div>

      {loading ? (
        <div className="rounded-xl border border-surface-200 bg-white p-6 text-sm text-surface-500">Loading property history...</div>
      ) : error ? (
        <div role="alert" className="flex gap-2 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      ) : history.length ? (
        <section className="space-y-4">
          {history.map((item) => {
            const workOrder = item.work_order;
            const timeline = [
              ...(item.updates || []).map((update) => ({
                id: `request-${update.id}`,
                status: update.status_display,
                notes: update.response,
                created_at: update.created_at,
              })),
              ...(workOrder?.updates || []).map((update, index) => ({
                id: `work-order-${index}-${update.created_at}`,
                status: update.status_display,
                notes: update.notes,
                created_at: update.created_at,
              })),
            ].sort((a, b) => new Date(a.created_at) - new Date(b.created_at));

            return (
              <article key={item.id} className="rounded-xl border border-surface-200 bg-white p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-primary-700">{item.category_display}</p>
                    <h2 className="mt-1 text-base font-semibold text-surface-950">{item.description}</h2>
                    <p className="mt-1 text-xs text-surface-500">
                      {item.property_unit_name ? `${item.property_unit_name} · ` : ""}
                      {item.tenant_name} · {new Date(item.created_at).toLocaleDateString()}
                    </p>
                  </div>
                  <span className="rounded-full bg-surface-100 px-2.5 py-1 text-[11px] font-semibold text-surface-700">{item.status_display}</span>
                </div>

                {workOrder && (
                  <section className="mt-5 rounded-lg bg-surface-50 p-4">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <p className="text-[11px] font-semibold uppercase tracking-wide text-surface-500">{workOrder.work_order_reference}</p>
                        <h3 className="mt-1 text-sm font-semibold text-surface-900">{workOrder.title}</h3>
                        <p className="mt-1 text-xs text-surface-600">{workOrder.status_display} · Scheduled {workOrder.scheduled_date || "date not set"}</p>
                      </div>
                      <p className="text-sm font-bold text-surface-900">
                        {workOrder.currency} {Number(workOrder.total_cost).toFixed(2)}
                      </p>
                    </div>
                    {workOrder.completion_notes && <p className="mt-3 text-xs leading-5 text-surface-600">{workOrder.completion_notes}</p>}
                    {workOrder.photos?.length > 0 && (
                      <div className="mt-4 grid gap-4 sm:grid-cols-2">
                        {["BEFORE", "AFTER"].map((phase) => {
                          const phasePhotos = workOrder.photos.filter((photo) => photo.phase === phase);
                          if (!phasePhotos.length) return null;
                          return (
                            <div key={phase} className="space-y-2">
                              <h4 className="text-xs font-semibold uppercase tracking-wider text-surface-500">
                                {phase === "BEFORE" ? "Before work" : "After work"}
                              </h4>
                              {phasePhotos.map((photo) => (
                                <div key={photo.id} className="space-y-1">
                                  <PrivateWorkOrderPhoto photo={photo} />
                                  <p className="truncate text-[11px] text-surface-500">{photo.original_filename}</p>
                                </div>
                              ))}
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </section>
                )}

                {timeline.length > 0 ? (
                  <ol className="mt-5 space-y-3 border-l border-surface-200 pl-4">
                    {timeline.map((entry) => (
                      <li key={entry.id} className="relative">
                        <span className="absolute -left-[1.3rem] top-1 h-2 w-2 rounded-full bg-primary-700" />
                        <p className="text-xs font-semibold text-surface-800">{entry.status}</p>
                        <p className="mt-1 text-xs leading-5 text-surface-600">{entry.notes}</p>
                        <time className="mt-1 block text-[11px] text-surface-400">{new Date(entry.created_at).toLocaleString()}</time>
                      </li>
                    ))}
                  </ol>
                ) : (
                  <div className="mt-5 flex items-center gap-2 text-xs text-surface-500">
                    <History className="h-4 w-4" />
                    No status updates recorded.
                  </div>
                )}
              </article>
            );
          })}
          <div className="flex items-center justify-between rounded-xl border border-surface-200 bg-white px-4 py-3">
            <button type="button" disabled={page <= 1} onClick={() => setPage((current) => current - 1)} className="min-h-9 rounded-lg border border-surface-300 px-3 text-xs font-semibold text-surface-700 disabled:opacity-50">
              Previous
            </button>
            <p className="text-xs text-surface-500">Page {page} of {totalPages}</p>
            <button type="button" disabled={page >= totalPages} onClick={() => setPage((current) => current + 1)} className="min-h-9 rounded-lg border border-surface-300 px-3 text-xs font-semibold text-surface-700 disabled:opacity-50">
              Next
            </button>
          </div>
        </section>
      ) : (
        <div className="rounded-xl border border-surface-200 bg-white p-8 text-center text-sm text-surface-500">No maintenance history is recorded for this property.</div>
      )}
    </div>
  );
}
